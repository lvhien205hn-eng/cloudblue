// 02/01 · #166 — Bộ đọc Ogg Opus gọn nhẹ cho cbmock: bóc gói theo bảng lacing, tách OpusHead và bỏ OpusTags.
package main

import (
	"bytes"
	"fmt"
)

// opusClip giữ gói đầu OpusHead (19 byte) và danh sách gói âm thanh Opus (mỗi gói 20 ms).
type opusClip struct {
	Head    []byte
	Packets [][]byte
}

// parseOggOpus tách các gói trong luồng Ogg theo bảng lacing, lấy gói 0 làm OpusHead,
// bỏ gói 1 (OpusTags) và trả về các gói Opus âm thanh còn lại.
func parseOggOpus(raw []byte) (*opusClip, error) {
	var packets [][]byte
	var cur bytes.Buffer
	pos := 0

	for pos < len(raw) {
		if pos+27 > len(raw) {
			return nil, fmt.Errorf("ogg: đầu trang bị cắt tại vị trí %d", pos)
		}
		if string(raw[pos:pos+4]) != "OggS" {
			return nil, fmt.Errorf("ogg: sai chữ ký tại vị trí %d", pos)
		}
		if raw[pos+4] != 0 {
			return nil, fmt.Errorf("ogg: phiên bản không hỗ trợ: %d", raw[pos+4])
		}
		hdrType := raw[pos+5]
		if hdrType&0x01 == 0 && cur.Len() > 0 {
			cp := make([]byte, cur.Len())
			copy(cp, cur.Bytes())
			packets = append(packets, cp)
			cur.Reset()
		}

		nSeg := int(raw[pos+26])
		if pos+27+nSeg > len(raw) {
			return nil, fmt.Errorf("ogg: bảng lacing bị cắt tại vị trí %d", pos)
		}
		lacing := raw[pos+27 : pos+27+nSeg]
		dataPos := pos + 27 + nSeg

		bodyLen := 0
		for _, l := range lacing {
			bodyLen += int(l)
		}
		if dataPos+bodyLen > len(raw) {
			return nil, fmt.Errorf("ogg: thân trang bị cắt tại vị trí %d", pos)
		}

		off := dataPos
		for _, l := range lacing {
			segLen := int(l)
			cur.Write(raw[off : off+segLen])
			off += segLen
			if segLen < 255 {
				cp := make([]byte, cur.Len())
				copy(cp, cur.Bytes())
				packets = append(packets, cp)
				cur.Reset()
			}
		}
		pos = dataPos + bodyLen
	}

	if cur.Len() > 0 {
		cp := make([]byte, cur.Len())
		copy(cp, cur.Bytes())
		packets = append(packets, cp)
	}

	if len(packets) < 3 {
		return nil, fmt.Errorf("ogg: quá ít gói (%d), cần OpusHead + OpusTags + gói âm thanh", len(packets))
	}

	head := packets[0]
	if len(head) < 19 || string(head[:8]) != "OpusHead" {
		return nil, fmt.Errorf("ogg: gói đầu không phải OpusHead hợp lệ (%d byte)", len(head))
	}
	if len(packets[1]) < 8 || string(packets[1][:8]) != "OpusTags" {
		return nil, fmt.Errorf("ogg: gói thứ hai không phải OpusTags")
	}
	head19 := make([]byte, 19)
	copy(head19, head[:19])

	audioPkts := make([][]byte, 0, len(packets)-2)
	for _, p := range packets[2:] {
		if len(p) > 0 {
			audioPkts = append(audioPkts, p)
		}
	}
	if len(audioPkts) == 0 {
		return nil, fmt.Errorf("ogg: không có gói âm thanh Opus nào")
	}

	return &opusClip{
		Head:    head19,
		Packets: audioPkts,
	}, nil
}
