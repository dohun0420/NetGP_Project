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

def main():

    server_ip = network_client.title()


    client = network_client.NetworkClient()
    world = world_view.ClientWorld()
    pico2d.open_canvas(WIDTH, HEIGHT)
    render = play_view.PlayView()
    last_frame_time = time.monotonic()


    if client.connect(server_ip, PORT):

        while True:
            msgs = client.poll()
            for name, value in msgs:
                world.apply_world_message(name, value)

            events = pico2d.get_events()
            for event in events:
                if event.type == pico2d.SDL_QUIT:
                    client.close()
                    return
                # [12/7] 로비 대기 화면에서도 ESC 로 종료한다 (게임 중 ESC 는 사용하지 않는다)
                if (not world.running and world.result is None and world.error_message is None
                        and event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_ESCAPE):
                    client.close()
                    return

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

            elif world.error_message is not None:
                pico2d.clear_canvas()
                render.draw_error(world)
                pico2d.update_canvas()
                break

            else:
                pico2d.clear_canvas()
                render.draw_lobby(world)
                pico2d.update_canvas()
                pico2d.delay(0.01)

    else:
        # [12/7] 접속 실패. (기존 조건 world.error_message is not None 은 이 시점에 항상 거짓이라 검은 화면만 나왔다)
        world.error_message = "서버에 접속할 수 없습니다."
        print(client.last_error)            # 자세한 원인(예: 연결 거부, 시간 초과)은 콘솔에 남긴다
        pico2d.clear_canvas()
        render.draw_error(world)
        pico2d.update_canvas()

    while True:
        events = pico2d.get_events()
        for event in events:
            if event.type == pico2d.SDL_QUIT:
                return
            elif event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_ESCAPE:
                return

        # [12/7] ESC 를 기다리는 동안에도 계속 다시 그린다. (한 번만 그리면 창을 최소화했다가 되돌리거나
        #        다른 창에 가려졌다 나타날 때 화면이 검게 남을 수 있다)
        pico2d.clear_canvas()
        if world.result is not None:
            render.draw_ending(world)
        else:
            render.draw_error(world)
        pico2d.update_canvas()
        pico2d.delay(0.1)

if __name__ == '__main__':
    main()