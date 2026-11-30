"""Send one Tribes 1 game-info query (UDP packet 0x62 0x01 0x02) to a server and print the reply.

The reply is printed as its byte count and its printable text (other bytes as dots); the fields
(server name, mission, player counts) show in that text. One query, no retries.

Usage:
  python tribes-server-info.py HOST [PORT] [--timeout SECONDS] [--hex]

  PORT        game port (default 28001)
  --timeout   seconds to wait for the reply (default 4)
  --hex       also print the reply as hex
Exit code 0 on a reply, 1 on no reply, 2 on bad arguments or a network error.
"""
import argparse
import socket
import sys

QUERY = bytes([0x62, 0x01, 0x02])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('host')
    parser.add_argument('port', type=int, nargs='?', default=28001)
    parser.add_argument('--timeout', type=float, default=4.0)
    parser.add_argument('--hex', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be 1-65535')
    if args.timeout <= 0:
        parser.error('--timeout must be positive')
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(args.timeout)
            s.sendto(QUERY, (args.host, args.port))
            data, addr = s.recvfrom(4096)
    except socket.timeout:
        print(f'no reply from {args.host}:{args.port} in {args.timeout:g} s')
        return 1
    except ConnectionResetError:  # Windows reports the ICMP "port unreachable" this way
        print(f'no server on {args.host}:{args.port} (port closed)')
        return 1
    except OSError as error:
        print(f'error: {error}', file=sys.stderr)
        return 2
    print(f'{len(data)} bytes from {addr[0]}:{addr[1]}')
    print(''.join(chr(b) if 32 <= b < 127 else '.' for b in data))
    if args.hex:
        print(data.hex(' '))
    return 0


if __name__ == '__main__':
    sys.exit(main())
