금괴를 찾아라 Ver.2 - 멀티플레이 협동 채굴
==========================================

[실행파일로 실행]
1. 서버 : dist\NetGP_Server\NetGP_Server.exe 실행
2. 클라이언트 (3명) : dist\NetGP_Client\connect_to_server.bat 실행 후 서버 IP 입력
   - 같은 PC에서 테스트할 때는 그냥 Enter (127.0.0.1)
   - 또는 명령 프롬프트에서  NetGP_Client.exe <서버IP>
3. 3명이 접속하면 게임이 자동으로 시작된다.
   ※ 다른 PC에서 접속할 경우 서버 PC 방화벽에서 포트 5000 (TCP) 을 허용해야 한다.

[조작]
  W A S D : 이동      Space : 채굴 / 상점에서 구매
  P : 상점 열기·닫기   ESC : 로비 · 종료 · 에러 화면에서 나가기

[소스코드로 실행]  (Python 3, pico2d 필요)
  서버 : 프로젝트 폴더에서  python server\server_main.py
  클라이언트 : client 폴더에서  python client_main.py <서버IP>

[폴더 구성]
  client\    클라이언트 소스 및 리소스(이미지 · 사운드 · 폰트)
  server\    서버 소스
  common\    서버 · 클라이언트 공용 (상수, 패킷 정의)
  packaging\ 실행파일 빌드 설정
  dist\      빌드된 실행파일 (NetGP_Server, NetGP_Client)
