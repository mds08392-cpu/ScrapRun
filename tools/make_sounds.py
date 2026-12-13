# 게임 효과음 / 배경음을 코드로 합성해 resources/sounds/*.wav로 저장한다 (외부 에셋 없이 표준 라이브러리만 사용).
# 실행: ScrapRun 폴더에서 python tools/make_sounds.py   (소리를 바꾸려면 아래 함수를 고친 뒤 다시 실행)
#
# 모든 소리는 22050Hz 16bit 모노. 난수 시드를 고정해서 실행할 때마다 같은 파일이 나온다.
import math
import os
import random
import struct
import wave

RATE = 22050
OUT_DIR = 'resources/sounds'
rand = random.Random(2026)


# ---------------- 기본 재료 ----------------
def silence(sec):
    return [0.0] * int(RATE * sec)


def noise(sec):
    return [rand.uniform(-1, 1) for _ in range(int(RATE * sec))]


def tone(freq, sec, shape='sine', freq_end=None):
    """freq -> freq_end로 미끄러지는 음 (sine / square / saw / tri)."""
    n = int(RATE * sec)
    out, phase = [], 0.0
    for i in range(n):
        f = freq if freq_end is None else freq + (freq_end - freq) * i / n
        phase += f / RATE
        p = phase % 1.0
        if shape == 'sine':
            v = math.sin(2 * math.pi * p)
        elif shape == 'square':
            v = 1.0 if p < 0.5 else -1.0
        elif shape == 'saw':
            v = 2 * p - 1
        else:
            v = 4 * abs(p - 0.5) - 1
        out.append(v)
    return out


def env(samples, attack=0.002, decay=None, curve=4.0):
    """앞은 attack초 동안 커지고, 뒤는 지수 감쇠 (decay=None이면 끝까지 선형으로 0)."""
    n = len(samples)
    a = max(1, int(RATE * attack))
    out = []
    for i, v in enumerate(samples):
        g = min(1.0, i / a)
        t = i / n
        g *= math.exp(-curve * t) if decay is None else math.exp(-i / (RATE * decay))
        out.append(v * g)
    return out


def lowpass(samples, cutoff):
    """1차 저역 통과 (cutoff Hz)."""
    rc = 1.0 / (2 * math.pi * cutoff)
    alpha = (1.0 / RATE) / (rc + 1.0 / RATE)
    out, y = [], 0.0
    for v in samples:
        y += alpha * (v - y)
        out.append(y)
    return out


def highpass(samples, cutoff):
    low = lowpass(samples, cutoff)
    return [a - b for a, b in zip(samples, low)]


def mix(*tracks, offsets=None):
    """여러 트랙을 더한다. offsets: 트랙별 시작 시간(초)."""
    offsets = offsets or [0] * len(tracks)
    n = max(int(RATE * o) + len(t) for t, o in zip(tracks, offsets))
    out = [0.0] * n
    for t, o in zip(tracks, offsets):
        s = int(RATE * o)
        for i, v in enumerate(t):
            out[s + i] += v
    return out


def gain(samples, g):
    return [v * g for v in samples]


def concat(*parts):
    out = []
    for p in parts:
        out += p
    return out


def save(name, samples, peak=0.9):
    """최대 진폭을 peak로 맞춰 16bit WAV로 저장한다."""
    m = max(1e-6, max(abs(v) for v in samples))
    k = peak / m
    data = b''.join(struct.pack('<h', int(max(-1, min(1, v * k)) * 32767)) for v in samples)
    path = os.path.join(OUT_DIR, name + '.wav')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)
    print('saved', path, f'{len(samples) / RATE:.2f}s')


# ---------------- 효과음 ----------------
def gunshot(body_cut=1800, thump_freq=90, length=0.32):
    crack = env(highpass(noise(0.05), 2500), attack=0.0005, decay=0.008)
    body = env(lowpass(noise(length), body_cut), attack=0.001, decay=length / 5)
    thump = env(tone(thump_freq * 1.8, 0.12, 'sine', thump_freq * 0.6), attack=0.001, decay=0.03)
    tail = env(lowpass(noise(length * 1.5), 500), attack=0.01, decay=length / 3)
    return mix(gain(crack, 0.8), body, gain(thump, 1.1), gain(tail, 0.35))


def click(freq=2400, length=0.03, level=1.0):
    c = env(highpass(noise(length), freq), attack=0.0003, decay=length / 6)
    ping = env(tone(freq * 0.8, length, 'square'), attack=0.0003, decay=length / 8)
    return gain(mix(c, gain(ping, 0.3)), level)


def metal_clank(base=420, length=0.35):
    partials = [(1.0, 1.0), (2.76, 0.6), (5.4, 0.35), (8.9, 0.2)]
    rings = [gain(env(tone(base * m, length, 'sine'), attack=0.0005, decay=length / (3 + i)), g)
             for i, (m, g) in enumerate(partials)]
    hit = env(highpass(noise(0.02), 1500), attack=0.0003, decay=0.004)
    return mix(hit, *rings)


def make_effects():
    save('shot', gunshot())
    save('shot_enemy', gunshot(body_cut=1300, thump_freq=75, length=0.36), peak=0.8)
    save('dry_fire', click(3000, 0.04))
    # 재장전: 탄창 빼기 -> 넣기 -> 노리쇠
    save('reload', mix(click(1800, 0.05), metal_clank(600, 0.12), click(2200, 0.06), metal_clank(900, 0.15),
                       offsets=[0.0, 0.02, 0.45, 0.47]))
    save('reload_done', mix(click(1500, 0.05), metal_clank(700, 0.18), offsets=[0, 0.01]), peak=0.7)
    # 피격: 둔탁한 퍽
    hit = mix(env(lowpass(noise(0.12), 900), attack=0.0005, decay=0.025),
              gain(env(tone(180, 0.1, 'sine', 70), attack=0.0005, decay=0.03), 0.8))
    save('hit', hit, peak=0.75)
    hurt = mix(env(lowpass(noise(0.2), 600), attack=0.0005, decay=0.05),
               gain(env(tone(130, 0.22, 'tri', 55), attack=0.001, decay=0.07), 1.2))
    save('hurt', hurt)
    save('impact', mix(env(highpass(noise(0.08), 1800), attack=0.0005, decay=0.012),
                       gain(metal_clank(1300, 0.12), 0.25)), peak=0.5)
    # 병사 쓰러짐: 낮은 신음 + 털썩
    groan = env(lowpass(tone(150, 0.45, 'saw', 85), 700), attack=0.03, decay=0.18)
    thud = env(lowpass(noise(0.25), 300), attack=0.002, decay=0.06)
    save('enemy_death', mix(gain(groan, 0.6), thud, offsets=[0, 0.35]), peak=0.8)
    save('player_death', mix(env(lowpass(tone(200, 0.9, 'saw', 60), 600), attack=0.02, decay=0.35),
                             env(lowpass(noise(0.4), 250), attack=0.002, decay=0.1), offsets=[0, 0.6]))
    save('dash', env(lowpass(highpass(noise(0.22), 500), 2600), attack=0.04, decay=0.07), peak=0.5)
    # 파밍 / 아이템
    save('pickup', concat(env(tone(660, 0.06, 'square'), decay=0.03), env(tone(990, 0.09, 'square'), decay=0.05)),
         peak=0.35)
    special = mix(*[gain(env(tone(f, 0.35, 'tri'), attack=0.003, decay=0.15), 0.8) for f in (523, 659, 784, 1046)],
                  offsets=[0, 0.07, 0.14, 0.21])
    save('pickup_special', special, peak=0.6)
    crunch = concat(*[concat(env(lowpass(noise(0.05), 2500), attack=0.001, decay=0.012), silence(0.05))
                      for _ in range(3)])
    save('eat', crunch, peak=0.5)
    save('heal', mix(env(tone(784, 0.4, 'sine'), attack=0.01, decay=0.15),
                     env(tone(1175, 0.4, 'sine'), attack=0.01, decay=0.15), offsets=[0, 0.08]), peak=0.45)
    save('click', click(1800, 0.025), peak=0.4)
    # 하루 시작: 종소리
    bell = mix(*[gain(env(tone(440 * m, 2.2, 'sine'), attack=0.002, decay=0.9 / (1 + i * 0.6)), g)
                 for i, (m, g) in enumerate([(1, 1.0), (2.0, 0.5), (2.76, 0.35), (5.4, 0.15)])])
    save('day_start', mix(bell, gain(bell, 0.6), offsets=[0, 0.9]), peak=0.55)
    # 차량 부품 장착: 렌치 철컹 두 번
    save('install', mix(metal_clank(380, 0.4), metal_clank(520, 0.35), click(1200, 0.05), offsets=[0, 0.22, 0.4]),
         peak=0.7)
    # 시동: 크랭킹(털털털) -> 부릉
    crank = concat(*[env(lowpass(noise(0.07), 400), attack=0.003, decay=0.02) + silence(0.05) for _ in range(6)])
    rev_n = int(RATE * 1.8)
    rev = [0.0] * rev_n
    ph = 0.0
    for i in range(rev_n):
        t = i / rev_n
        f = 32 + 55 * math.sin(min(1.0, t * 2.2) * math.pi / 2) - 12 * max(0.0, t - 0.6)
        ph += f / RATE
        rev[i] = (1.0 if ph % 1 < 0.35 else -0.6) * (1 - 0.6 * t)
    rev = lowpass(rev, 700)
    save('engine', concat(crank, rev), peak=0.8)
    # 탈출 완료: 올라가는 휘익 + 화음
    sweep = env(tone(300, 0.6, 'tri', 1200), attack=0.05, decay=0.35)
    chord = mix(*[env(tone(f, 0.8, 'sine'), attack=0.01, decay=0.35) for f in (523, 659, 784)])
    save('extract', mix(gain(sweep, 0.5), chord, offsets=[0, 0.45]), peak=0.6)
    save('extract_tick', env(tone(880, 0.05, 'sine'), attack=0.002, decay=0.02), peak=0.3)
    # 승리 / 실패 짧은 음악
    notes = [(523, 0.18), (659, 0.18), (784, 0.18), (1046, 0.5), (784, 0.18), (1046, 0.9)]
    t, parts, offs = 0.0, [], []
    for f, d in notes:
        parts.append(mix(env(tone(f, d + 0.3, 'square'), attack=0.005, decay=d / 1.5),
                         gain(env(tone(f / 2, d + 0.3, 'tri'), attack=0.005, decay=d), 0.8)))
        offs.append(t)
        t += d
    save('victory', mix(*parts, offsets=offs), peak=0.5)
    notes = [(392, 0.35), (370, 0.35), (349, 0.35), (262, 1.4)]
    t, parts, offs = 0.0, [], []
    for f, d in notes:
        parts.append(lowpass(env(tone(f, d + 0.4, 'saw'), attack=0.01, decay=d / 1.3), 1500))
        offs.append(t)
        t += d
    save('game_over', mix(*parts, offsets=offs), peak=0.5)
    save('alert', concat(env(tone(1200, 0.05, 'square'), decay=0.02), env(tone(1600, 0.07, 'square'), decay=0.03)),
         peak=0.25)


# ---------------- 배경음 (반복 재생) ----------------
def make_ambient():
    """어두운 저음 화음이 천천히 바뀌는 24초 반복 배경음. 앞뒤를 이어 붙였을 때 끊기지 않게 마지막을 처음과 섞는다."""
    chords = [(55.0, 82.4, 130.8), (49.0, 73.4, 116.5), (43.7, 65.4, 110.0), (49.0, 73.4, 123.5)]
    seg = 6.0
    total = int(RATE * seg * len(chords))
    out = [0.0] * total
    for ci, chord in enumerate(chords):
        start = int(RATE * seg * ci)
        n = int(RATE * (seg + 1.5))
        for f in chord:
            ph = rand.random()
            for i in range(n):
                t = i / RATE
                fade = min(1.0, t / 1.5) * min(1.0, (seg + 1.5 - t) / 1.5)
                ph += f * (1 + 0.003 * math.sin(t * 0.7)) / RATE
                v = math.sin(2 * math.pi * ph) + 0.3 * math.sin(4 * math.pi * ph)
                out[(start + i) % total] += v * fade * 0.25
    wind = lowpass(lowpass(noise(seg * len(chords)), 300), 300)
    for i in range(total):
        t = i / RATE
        out[i] += wind[i] * 2.5 * (0.6 + 0.4 * math.sin(2 * math.pi * t / (seg * 2)))
    save('bgm_ambient', out, peak=0.5)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    make_effects()
    make_ambient()


if __name__ == '__main__':
    main()
