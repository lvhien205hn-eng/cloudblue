// gv_cu.go — cầu nối API gVisor bản cũ cho Windows Server 2012 R2 / 8.1 (Go 1.20).
// 02/01r5 · #173
//go:build cu

package main

import (
	"context"
	"net/netip"

	"gvisor.dev/gvisor/pkg/tcpip"
	"gvisor.dev/gvisor/pkg/tcpip/adapters/gonet"
	"gvisor.dev/gvisor/pkg/tcpip/link/channel"
	"gvisor.dev/gvisor/pkg/tcpip/stack"
	"gvisor.dev/gvisor/pkg/tcpip/transport/udp"
	"gvisor.dev/gvisor/pkg/waiter"
)

func gvTienTo(ip netip.Addr, bits int) tcpip.AddressWithPrefix {
	return tcpip.AddressWithPrefix{
		Address:   tcpip.AddrFromSlice(ip.AsSlice()),
		PrefixLen: bits,
	}
}

// gvDich = địa chỉ + cổng mà ứng dụng trong máy muốn tới.
func gvDich(id stack.TransportEndpointID) (netip.Addr, uint16) {
	ip, _ := netip.AddrFromSlice(id.LocalAddress.AsSlice())
	return ip.Unmap(), id.LocalPort
}

func gvNewUDPConn(st *stack.Stack, wq *waiter.Queue, ep tcpip.Endpoint) *gonet.UDPConn {
	return gonet.NewUDPConn(st, wq, ep)
}

func gvVongRa(ctx context.Context, ep *channel.Endpoint, out func([]byte)) {
	for {
		p := ep.ReadContext(ctx)
		if p.IsNil() {
			return
		}
		b := p.ToView()
		out(b.AsSlice())
		b.Release()
		p.DecRef()
	}
}

func gvGanUDP(st *stack.Stack, loc func(id stack.TransportEndpointID) (boQua, tuChoi bool), xuLy func(*udp.ForwarderRequest)) {
	fwd := udp.NewForwarder(st, xuLy)
	st.SetTransportProtocolHandler(udp.ProtocolNumber, func(id stack.TransportEndpointID, pkt stack.PacketBufferPtr) bool {
		boQua, tuChoi := loc(id)
		if boQua {
			return true
		}
		if tuChoi {
			return false
		}
		return fwd.HandlePacket(id, pkt)
	})
}
