package main

import (
	"flag"
	"fmt"
	"os"
)

const VER = "02.01c"

func main() {
	if len(os.Args) < 2 {
		fmt.Println("cbvpn", VER, "— lệnh: chay | tun | thu | thu-nuoc | version")
		os.Exit(2)
	}
	switch os.Args[1] {
	case "version":
		fmt.Println(VER)
	case "chay":
		lenhChay(os.Args[2:])
	case "tun":
		lenhTun(os.Args[2:])
	case "thu-nuoc":
		lenhThuNuoc(os.Args[2:])
	case "thu":
		f := flag.NewFlagSet("thu", flag.ExitOnError)
		c := f.String("csv", "", "tệp danh sách VPN Gate")
		cc := f.String("cc", "", "chỉ thử nước này")
		n := f.Int("n", 0, "tối đa bao nhiêu máy")
		s := f.Int("song", 8, "thử song song")
		t := f.Int("tai", 0, "tải thử bao nhiêu byte để đo tốc độ")
		_ = f.Parse(os.Args[2:])
		lenhThu(*c, *cc, *s, *n, *t)
	default:
		fmt.Println("lệnh lạ:", os.Args[1])
		os.Exit(2)
	}
}
