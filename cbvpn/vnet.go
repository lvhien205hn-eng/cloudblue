// vnet.go — ngăn xếp mạng riêng trong tiến trình (gVisor): gói IP của đường VPN vào / ra ở đây, Windows không hề thấy card mạng mới.
package main

import (
	"context"
	"errors"
	"fmt"
	"math/rand/v2"
	"net"
	"net/netip"
	"time"

	"gvisor.dev/gvisor/pkg/buffer"
	"gvisor.dev/gvisor/pkg/tcpip"
	"gvisor.dev/gvisor/pkg/tcpip/adapters/gonet"
	"gvisor.dev/gvisor/pkg/tcpip/header"
	"gvisor.dev/gvisor/pkg/tcpip/link/channel"
	"gvisor.dev/gvisor/pkg/tcpip/network/ipv4"
	"gvisor.dev/gvisor/pkg/tcpip/stack"
	"gvisor.dev/gvisor/pkg/tcpip/transport/icmp"
	"gvisor.dev/gvisor/pkg/tcpip/transport/tcp"
	"gvisor.dev/gvisor/pkg/tcpip/transport/udp"
)

const vnic = 1

type vnet struct {
	st   *stack.Stack
	ep   *channel.Endpoint
	dns  []netip.Addr
	stop context.CancelFunc
}

// newVnet: ip = địa chỉ trong đường hầm; out = gửi 1 gói IP ra đường VPN.
func newVnet(ip netip.Addr, dns []netip.Addr, mtu int, out func([]byte)) (*vnet, error) {
	st := stack.New(stack.Options{
		NetworkProtocols:   []stack.NetworkProtocolFactory{ipv4.NewProtocol},
		TransportProtocols: []stack.TransportProtocolFactory{tcp.NewProtocol, udp.NewProtocol, icmp.NewProtocol4},
	})
	// đường đi nước ngoài trễ cao → cửa sổ TCP phải lớn mới hết tốc độ
	sack := tcpip.TCPSACKEnabled(true)
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &sack)
	mod := tcpip.TCPModerateReceiveBufferOption(true)
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &mod)
	rb := tcpip.TCPReceiveBufferSizeRangeOption{Min: 4 << 10, Default: 1 << 20, Max: 8 << 20}
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &rb)
	sb := tcpip.TCPSendBufferSizeRangeOption{Min: 4 << 10, Default: 512 << 10, Max: 4 << 20}
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &sb)
	cc := tcpip.CongestionControlOption("cubic")
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &cc)
	ep := channel.New(1024, uint32(mtu), "")
	if e := st.CreateNIC(vnic, ep); e != nil {
		return nil, fmt.Errorf("mạng trong tiến trình: %v", e)
	}
	pa := tcpip.ProtocolAddress{Protocol: ipv4.ProtocolNumber, AddressWithPrefix: netip.PrefixFrom(ip, 32)}
	if e := st.AddProtocolAddress(vnic, pa, stack.AddressProperties{}); e != nil {
		return nil, fmt.Errorf("mạng trong tiến trình: %v", e)
	}
	st.AddRoute(tcpip.Route{Destination: header.IPv4EmptySubnet, NIC: vnic})
	ctx, cancel := context.WithCancel(context.Background())
	v := &vnet{st: st, ep: ep, dns: dns, stop: cancel}
	go func() {
		for {
			p := ep.ReadContext(ctx)
			if p == nil {
				return
			}
			b := p.ToView()
			out(b.AsSlice())
			b.Release()
			p.DecRef()
		}
	}()
	return v, nil
}

// in: gói IP vừa giải mã từ đường VPN.
func (v *vnet) in(ip []byte) {
	if len(ip) < 20 || ip[0]>>4 != 4 {
		return
	}
	p := stack.NewPacketBuffer(stack.PacketBufferOptions{Payload: buffer.MakeWithData(append([]byte(nil), ip...))})
	v.ep.InjectInbound(ipv4.ProtocolNumber, p)
	p.DecRef()
}

func (v *vnet) Close() {
	v.stop()
	v.st.Close()
}

func full(ap netip.AddrPort) tcpip.FullAddress {
	return tcpip.FullAddress{NIC: vnic, Addr: tcpip.AddrFromSlice(ap.Addr().AsSlice()), Port: ap.Port()}
}

func (v *vnet) dialTCP(ctx context.Context, ap netip.AddrPort) (net.Conn, error) {
	return gonet.DialContextTCP(ctx, v.st, full(ap), ipv4.ProtocolNumber)
}

func (v *vnet) dialUDP(ap netip.AddrPort) (net.Conn, error) {
	r := full(ap)
	return gonet.DialUDP(v.st, nil, &r, ipv4.ProtocolNumber)
}

// lookup: hỏi tên miền QUA đường VPN (không lộ ra mạng nhà).
func (v *vnet) lookup(ctx context.Context, host string) ([]netip.Addr, error) {
	if a, err := netip.ParseAddr(host); err == nil {
		return []netip.Addr{a.Unmap()}, nil
	}
	sv := append(append([]netip.Addr{}, v.dns...), netip.AddrFrom4([4]byte{1, 1, 1, 1}), netip.AddrFrom4([4]byte{8, 8, 8, 8}))
	var last error
	for _, s := range sv {
		r := &net.Resolver{PreferGo: true, Dial: func(ctx context.Context, nw, _ string) (net.Conn, error) {
			ap := netip.AddrPortFrom(s, 53)
			if len(nw) >= 3 && nw[:3] == "tcp" {
				return v.dialTCP(ctx, ap)
			}
			return v.dialUDP(ap)
		}}
		c, cancel := context.WithTimeout(ctx, 4*time.Second)
		as, err := r.LookupNetIP(c, "ip4", host)
		cancel()
		if err == nil && len(as) > 0 {
			for i := range as {
				as[i] = as[i].Unmap()
			}
			rand.Shuffle(len(as), func(i, j int) { as[i], as[j] = as[j], as[i] })
			return as, nil
		}
		last = err
		if ctx.Err() != nil {
			break
		}
	}
	if last == nil {
		last = errors.New("không tìm được tên miền")
	}
	return nil, last
}

// Dial mở 1 kết nối TCP tới host:port qua đường VPN.
func (v *vnet) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	as, err := v.lookup(ctx, host)
	if err != nil {
		return nil, err
	}
	var last error
	for i, a := range as {
		if i >= 3 {
			break
		}
		if !a.Is4() {
			continue
		}
		c, cancel := context.WithTimeout(ctx, 8*time.Second)
		conn, err := v.dialTCP(c, netip.AddrPortFrom(a, port))
		cancel()
		if err == nil {
			return conn, nil
		}
		last = err
	}
	if last == nil {
		last = errors.New("đích chỉ có IPv6")
	}
	return nil, last
}
