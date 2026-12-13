# 효과음 / 배경음 재생 (pico2d의 SDL_mixer 사용).
# 소리 파일은 resources/sounds/<이름>.wav (tools/make_sounds.py로 만든다). 처음 쓸 때 읽어서 캐시한다.
# 오디오 장치가 없거나 파일이 없으면 조용히 무시한다 (게임은 소리 없이 그대로 진행).
#
#   sound.play('shot')                         효과음 (볼륨 0~1)
#   sound.play_at('shot_enemy', x, y)          월드 좌표 소리: 듣는 사람(플레이어)과 멀수록 작게, HEAR_DIST 밖이면 안 들림
#   sound.play_music('bgm_ambient')            배경음 반복 재생 / stop_music()
#   sound.toggle_mute()                        M키: 전체 소리 끄기/켜기

import math

from sdl2.sdlmixer import (Mix_AllocateChannels, Mix_HaltChannel, Mix_LoadMUS, Mix_LoadWAV, Mix_PlayChannel,
                           Mix_PlayMusic, Mix_HaltMusic, Mix_Volume, Mix_VolumeMusic)

SOUND_DIR = 'resources/sounds'
CHANNELS = 32           # 동시에 낼 수 있는 효과음 수 (기본 8개로는 연사 + 적 사격이 끊긴다)
HEAR_DIST = 900         # 이 거리(px) 밖의 월드 소리는 들리지 않는다
MASTER_VOLUME = 0.8     # 효과음 전체 볼륨
MUSIC_VOLUME = 0.35     # 배경음 볼륨

# 소리별 기본 볼륨 (없으면 1.0)
VOLUME = {
    'shot': 0.55, 'shot_enemy': 0.5, 'reload': 0.6, 'reload_done': 0.5, 'dry_fire': 0.6,
    'hit': 0.55, 'hurt': 0.8, 'impact': 0.35, 'enemy_death': 0.7, 'dash': 0.4,
    'pickup': 0.6, 'pickup_special': 0.8, 'eat': 0.6, 'heal': 0.6, 'click': 0.5,
    'day_start': 0.7, 'install': 0.8, 'engine': 0.9, 'extract': 0.8, 'extract_tick': 0.5,
    'victory': 0.8, 'game_over': 0.8, 'player_death': 0.8, 'alert': 0.5,
}

_chunks = {}            # 이름 -> Mix_Chunk 포인터 (None = 읽기 실패)
_music = {}
_ready = False
muted = False
listener = None         # play_at 거리 계산 기준 (x, y 속성을 가진 오브젝트, 보통 플레이어)


def init():
    """open_canvas 뒤에 한 번 부른다 (믹서 채널 수 늘리기)."""
    global _ready
    try:
        Mix_AllocateChannels(CHANNELS)
        _ready = True
    except Exception:
        _ready = False


def _chunk(name):
    if name not in _chunks:
        try:
            ptr = Mix_LoadWAV(f'{SOUND_DIR}/{name}.wav'.encode('utf-8'))
            _chunks[name] = ptr if ptr else None
        except Exception:
            _chunks[name] = None
    return _chunks[name]


def play(name, volume=1.0):
    """효과음 한 번 재생."""
    if not _ready or muted or volume <= 0:
        return
    chunk = _chunk(name)
    if chunk is None:
        return
    channel = Mix_PlayChannel(-1, chunk, 0)
    if channel >= 0:
        Mix_Volume(channel, max(1, min(128, int(128 * MASTER_VOLUME * VOLUME.get(name, 1.0) * volume))))


def play_at(name, x, y, volume=1.0):
    """월드 좌표 (x, y)에서 난 소리. listener와 멀수록 작게 (HEAR_DIST 밖이면 재생 안 함)."""
    if listener is None:
        play(name, volume)
        return
    d = math.hypot(x - listener.x, y - listener.y)
    if d >= HEAR_DIST:
        return
    k = 1.0 - d / HEAR_DIST
    play(name, volume * (0.15 + 0.85 * k * k))


def play_music(name):
    """배경음을 반복 재생한다 (이미 나오고 있던 배경음은 바뀐다)."""
    if not _ready:
        return
    if name not in _music:
        try:
            ptr = Mix_LoadMUS(f'{SOUND_DIR}/{name}.wav'.encode('utf-8'))
            _music[name] = ptr if ptr else None
        except Exception:
            _music[name] = None
    if _music[name] is None:
        return
    Mix_PlayMusic(_music[name], -1)
    Mix_VolumeMusic(0 if muted else int(128 * MUSIC_VOLUME))


def stop_music():
    if _ready:
        Mix_HaltMusic()


def stop_all():
    """효과음 전부 정지 (화면 전환 때)."""
    if _ready:
        Mix_HaltChannel(-1)


def toggle_mute():
    """전체 소리 끄기/켜기. 반환: 지금 꺼져 있으면 True."""
    global muted
    muted = not muted
    if _ready:
        Mix_VolumeMusic(0 if muted else int(128 * MUSIC_VOLUME))
        if muted:
            Mix_HaltChannel(-1)
    return muted
