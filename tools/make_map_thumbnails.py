# 맵 선택 창(objects/map_select.py)에 쓰는 맵 미리보기 이미지를 만든다.
# 맵 전체를 화면 크기 조각으로 나눠 그린 뒤 이어 붙이고 THUMB_SIZE로 줄여 resources/images/ui/maps/<이름>.png에 저장한다.
# 실행: ScrapRun 폴더에서 python tools/make_map_thumbnails.py   (Pillow 필요, 맵을 고친 뒤 다시 실행)
import os
import sys

sys.path.insert(0, os.getcwd())

import pico2d.pico2d as core
import sdl2
from PIL import Image
from pico2d import clear_canvas, close_canvas, draw_rectangle, open_canvas

from core.camera import camera
from core.world import World
from objects.tile_map import TileMap

VIEW_W, VIEW_H = 960, 720
THUMB_SIZE = 192
OUT_DIR = 'resources/images/ui/maps'
TARGETS = ('farm_big', 'factory', 'harbor')


def grab():
    """지금 그린 화면을 PIL 이미지로 읽는다."""
    surf = sdl2.SDL_CreateRGBSurface(0, VIEW_W, VIEW_H, 32, 0x00ff0000, 0x0000ff00, 0x000000ff, 0xff000000)
    sdl2.SDL_RenderReadPixels(core.renderer, None, sdl2.SDL_PIXELFORMAT_ARGB8888,
                              surf.contents.pixels, surf.contents.pitch)
    s = surf.contents
    buf = (sdl2.Uint8 * (s.pitch * s.h)).from_address(s.pixels)
    img = Image.frombuffer('RGBA', (s.w, s.h), bytes(buf), 'raw', 'BGRA', s.pitch, 1).convert('RGB')
    sdl2.SDL_FreeSurface(surf)
    return img


def render_map(name):
    world = World()
    tile_map = TileMap(f'resources/images/maps/{name}.json')
    world.add_object(tile_map, World.LAYER_BG)
    world.add_objects(tile_map.map_objects, World.LAYER_ITEM)
    camera.set_world_size(tile_map.width, tile_map.height)
    full = Image.new('RGB', (tile_map.width, tile_map.height))
    for top in range(0, tile_map.height, VIEW_H):
        for left in range(0, tile_map.width, VIEW_W):
            camera.x = left
            camera.y = tile_map.height - top - VIEW_H     # 화면 위쪽이 맵의 top 줄에 오게
            clear_canvas()
            draw_rectangle(0, 0, VIEW_W, VIEW_H, 0, 0, 0, 255, True)
            world.draw()
            full.paste(grab(), (left, top))
    return full.resize((THUMB_SIZE, THUMB_SIZE * tile_map.height // tile_map.width), Image.LANCZOS)


def main():
    open_canvas(VIEW_W, VIEW_H)
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in TARGETS:
        path = os.path.join(OUT_DIR, f'{name}.png')
        render_map(name).save(path)
        print('saved', path)
    close_canvas()


if __name__ == '__main__':
    main()
