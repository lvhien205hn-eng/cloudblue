// gv_moi.go — cầu nối API gVisor bản mới (Go 1.27).
// 02/01r5 · #173
//go:build !cu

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

func gvTienTo(ip netip.Addr, bits int) netip.Prefix {
	return netip.PrefixFrom(ip, bits)
}

// gvDich = địa chỉ + cổng mà ứng dụng trong máy muốn tới.
func gvDich(id stack.TransportEndpointID) (netip.Addr, uint16) {
	return id.Local.Addr().Unmap(), id.Local.Port()
}

func gvNewUDPConn(_ *stack.Stack, wq *waiter.Queue, ep tcpip.Endpoint) *gonet.UDPConn {
	return gonet.NewUDPConn(wq, ep)
}

func gvVongRa(ctx context.Context, ep *channel.Endpoint, out func([]byte)) {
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
}

func gvGanUDP(st *stack.Stack, loc func(id stack.TransportEndpointID) (boQua, tuChoi bool), xuLy func(*udp.ForwarderRequest)) {
	fwd := udp.NewForwarder(st, func(r *udp.ForwarderRequest) bool {
		boQua, tuChoi := loc(r.ID())
		if boQua {
			return true
		}
		if tuChoi {
			return false
		}
		xuLy(r)
		return true
	})
	st.SetTransportProtocolHandler(udp.ProtocolNumber, fwd.HandlePacket)
}
