"""개발 서버 실행:  python run.py

같은 와이파이(LAN)의 다른 기기에서도 접속할 수 있도록 0.0.0.0 에 바인딩한다.
이 PC에서만 열고 싶으면:  HOST=127.0.0.1 python run.py
"""
import os
import socket

from app.main import app


def get_lan_ip() -> str:
    """현재 PC의 LAN(와이파이) IP 주소를 구한다. 실제로 패킷을 보내지는 않는다."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    debug = os.getenv("DEBUG", "1") == "1"

    print(f" * 이 PC에서 접속:        http://127.0.0.1:{port}")
    if host == "0.0.0.0":
        print(f" * 같은 와이파이에서 접속: http://{get_lan_ip()}:{port}")

    app.run(host=host, port=port, debug=debug)
