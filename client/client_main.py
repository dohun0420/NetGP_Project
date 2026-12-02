# client 진입점 정의
import network_client
import world_view
import pico2d
import play_view
import time
import sys, os
sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))
from common.constants import PORT, WIDTH, HEIGHT
from common import protocol

# 본문은 render 시험은 world_view.py에서 수행한다. (world_view.py는 단독으로 실행 가능)
def main():
    # [임시 추가 - 나중에 삭제] 창 열기 전 서버 IP 먼저 입력받기 (응답 없음 방지)
    server_ip = network_client.title()
    # [임시 추가 끝]

    client = network_client.NetworkClient()
    world = world_view.ClientWorld()
    pico2d.open_canvas(WIDTH, HEIGHT)
    render = play_view.PlayView()
    last_frame_time = time.monotonic()

    # [임시 추가 - 나중에 삭제] 한 PC 테스트 시 UDP 포트 충돌 무시용
    client.connect_udp(PORT - 1)
    # [임시 추가 끝]

    if client.connect(server_ip, PORT):
        '''
        # 서버로부터 게임 시작 패킷을 받았다고 가정하고 world를 초기화한다. (실제 게임에서는 서버에서 패킷을 받아서 world를 초기화한다)
        '임의의 테스트 값'

        name = 'StoC_GAME_START'
        time_limit = 180
        costs = (10, 14, 24, 40)
        players = [(0, 100, 200), (1, 100, 100), (2, 900, 400)]
        gold_count = 3
        golds = [(7, 1000, 1), (8, 100, 200), (9, 300, 400)]
        value = (time_limit, costs, players, gold_count, golds)
        msgs = [(name, value)]
        '''
        while True:
            msgs = client.poll()
            for name, value in msgs:
                world.apply_world_message(name, value)

            # [임시 추가 - 나중에 삭제] 로비 대기 중 창 닫기 및 응답 없음 방지용 이벤트 처리
            events = pico2d.get_events()
            for event in events:
                if event.type == pico2d.SDL_QUIT:
                    client.close()
                    return
            # [임시 추가 끝]

            if world.running:
                world.handle_event(events, client)
                dt = time.monotonic() - last_frame_time
                world.update(dt)
                last_frame_time = time.monotonic()
                render.update(world)
                pico2d.clear_canvas()
                render.draw(world)
                pico2d.update_canvas()
                pico2d.delay(0.01)
            elif world.result is not None:
                pico2d.clear_canvas()
                render.draw_ending(world)
                pico2d.update_canvas()
                break
            # [임시 추가 - 나중에 삭제] 1명 이탈 강제 종료(ERROR) 화면 표시
            elif world.error_message is not None:
                pico2d.clear_canvas()
                render.draw_error(world)
                pico2d.update_canvas()
                break
            # [임시 추가 끝]
            # [임시 추가 - 나중에 삭제] 3명 모이기 전 로비 대기 화면 표시 (응답 없음 방지)
            else:
                pico2d.clear_canvas()
                render.draw_lobby(world)
                pico2d.update_canvas()
                pico2d.delay(0.01)
            # [임시 추가 끝]
            #msgs = client.poll()  # 테스트시 위의 같은 코드를 주석처리 하고 해당 코드를 활성화
    # [임시 추가 - 나중에 삭제] 서버 접속 실패 시 에러 화면 표시
    elif world.error_message is not None:
        world.error_message = getattr(client, 'last_error', None) or "서버에 접속할 수 없습니다."
        pico2d.clear_canvas()
        render.draw_error(world)
        pico2d.update_canvas()
    # [임시 추가 끝]

    while True:
        events = pico2d.get_events()
        for event in events:
            if event.type == pico2d.SDL_QUIT:
                return
            elif event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_ESCAPE:
                return
        # [임시 추가 - 나중에 삭제] 종료 화면 CPU 점유율 방지용 딜레이
        pico2d.delay(0.1)
        # [임시 추가 끝]


if __name__ == '__main__':
    main()