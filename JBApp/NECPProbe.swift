import Darwin
import Foundation

/// Reachability probe for necp_set_socket_resolver_signature_from_parameters.
/// Option 0x1120 (index 0x11f in BTJ table at 0xa7c5230, confirmed [O]) dispatches
/// to 0xa7c470c → 0xa7c4798 → 0xa51f4f4 for AF_INET/AF_INET6 sockets.
/// sooptcopyin copies exactly 16 bytes into socket+0x1d0 (confirmed [O]).
/// TLV byte 9 bit 0: 0 = "new" path, 1 = "update" path.
enum NECPProbe {
    private static let SOL_SOCKET_VAL: Int32 = 0xffff
    private static let IPPROTO_TCP: Int32 = 6
    private static let IPPROTO_IP: Int32 = 0
    private static let PF_SYSTEM: Int32 = 32
    private static let SYSPROTO_CONTROL: Int32 = 2
    // Confirmed [O]: jumptable index 0x11f → sopt_name = 0x1001+0x11f = 0x1120
    private static let NECP_RESOLVER_SIG_OPT: Int32 = 0x1120

    // Exactly 16 bytes — sooptcopyin requires optlen == 16 exactly.
    private static func blob16(byte9: UInt8 = 0) -> Data {
        var d = Data(repeating: 0, count: 16)
        d[9] = byte9
        return d
    }

    static func run() -> [String] {
        var lines = ["necpfuzz v2 — confirmed opt=0x1120 reachability probe (§142.6)"]
        lines.append(String(format: "  target: necp_set_socket_resolver_signature_from_parameters @ 0xa51f4f4"))
        lines.append(String(format: "  dispatch: BTJ[0x11f] → 0xa7c470c → 0xa7c4798 → fn"))
        lines.append(String(format: "  TLV: 16 bytes at socket+0x1d0; byte9 bit0 = new(0)/update(1)"))

        let levels: [(Int32, String)] = [
            (SOL_SOCKET_VAL, "SOL_SOCKET=0xffff"),
            (IPPROTO_TCP,    "IPPROTO_TCP=6"),
            (IPPROTO_IP,     "IPPROTO_IP=0"),
        ]
        let blobs16: [(String, Data)] = [
            ("new_all_zero",   blob16(byte9: 0x00)),
            ("update_all_zero",blob16(byte9: 0x01)),
            ("new_nonzero_key",{ var d = blob16(byte9: 0x00); d[0] = 0xde; d[1] = 0xad; d[4] = 0x41; return d }()),
        ]

        for af in [AF_INET, AF_INET6] {
            let fd = socket(Int32(af), SOCK_STREAM, IPPROTO_TCP)
            guard fd >= 0 else {
                lines.append(String(format: "  socket AF=%d failed errno=%d", af, errno))
                continue
            }
            defer { close(fd) }
            lines.append(String(format: "  --- AF_%@ (fd=%d) ---",
                                 af == AF_INET ? "INET" : "INET6", fd))
            for (lvl, lbl) in levels {
                for (bname, blob) in blobs16 {
                    var rc: Int32 = -1
                    blob.withUnsafeBytes { raw in
                        rc = setsockopt(fd, lvl, NECP_RESOLVER_SIG_OPT,
                                        raw.baseAddress, socklen_t(blob.count))
                    }
                    let err = rc == 0 ? 0 : errno
                    let errStr = rc == 0 ? "OK" : String(format: "errno=%d(%@)", err,
                                                          String(cString: strerror(err)))
                    lines.append(String(format: "    setsockopt level=%@ opt=0x1120 blob=%@ -> %@",
                                        lbl, bname, errStr))
                }
            }
        }

        // Also scan the full 0x1001..0x1137 range with SOL_SOCKET to see which succeed
        // (baseline: how many options in this range are reachable at all from TCP fd).
        lines.append("  --- range scan 0x1001..0x1030 with SOL_SOCKET ---")
        let scanFd = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP)
        if scanFd >= 0 {
            defer { close(scanFd) }
            var blob = blob16(byte9: 0)
            var accepted: [Int32] = []
            var unusual: [(Int32, Int32)] = []
            for opt: Int32 in 0x1001...0x1030 {
                var rc: Int32 = -1
                blob.withUnsafeBytes { raw in
                    rc = setsockopt(scanFd, SOL_SOCKET_VAL, opt, raw.baseAddress, 16)
                }
                let err = errno
                if rc == 0 { accepted.append(opt) }
                else if err != ENOPROTOOPT && err != EINVAL && err != ENOTCONN {
                    unusual.append((opt, err))
                }
            }
            if accepted.isEmpty && unusual.isEmpty {
                lines.append("    all ENOPROTOOPT/EINVAL — SOL_SOCKET+0x1001-0x1030 not reachable via TCP")
            } else {
                for opt in accepted { lines.append(String(format: "    OK opt=%#x", opt)) }
                for (opt, err) in unusual {
                    lines.append(String(format: "    unusual opt=%#x errno=%d(%@)",
                                        opt, err, String(cString: strerror(err))))
                }
            }
        }

        // PF_SYSTEM control socket (NECP session open path — expected EPERM for uid 501).
        let ctl = socket(PF_SYSTEM, SOCK_DGRAM, SYSPROTO_CONTROL)
        if ctl >= 0 {
            defer { close(ctl) }
            lines.append("  PF_SYSTEM/SYSPROTO_CONTROL socket: opened ok")
            var rc: Int32 = -1
            var blob = blob16(byte9: 0)
            blob.withUnsafeBytes { raw in
                rc = setsockopt(ctl, SOL_SOCKET_VAL, NECP_RESOLVER_SIG_OPT, raw.baseAddress, 16)
            }
            lines.append(String(format: "    setsockopt opt=0x1120 -> %@",
                                 rc == 0 ? "OK" : "errno=\(errno)(\(String(cString: strerror(errno))))"))
        } else {
            lines.append("  PF_SYSTEM: socket failed errno=\(errno)")
        }

        lines.append("  [O] BTJ dispatch pinned; reachability from uid=501 requires device run")
        return lines
    }
}
