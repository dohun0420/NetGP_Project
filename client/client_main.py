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

    # [임시 추가 - 나중에 삭제] 한 PC 테스트 시 UDP 포트 충돌 무시용
    client.connect_udp(PORT - 1)
    # [임시 추가 끝]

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

    elif world.error_message is not None:
        world.error_message = getattr(client, 'last_error', None) or "서버에 접속할 수 없습니다."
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

        pico2d.delay(0.1)

if __name__ == '__main__':
    main()