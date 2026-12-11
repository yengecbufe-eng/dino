import os
import math
import random
import struct
import wave
import json
import datetime
from pygame import Rect

TITLE = "Dinozor Koşusu"
WIDTH = 800
HEIGHT = 400

GROUND_Y = 320          # Zeminin çizgisi (dinozorun ayaklarının hizası)
DINO_X = 80
GRAVITY = 0.9
JUMP_SPEED = -16
PIXEL = 4               # Her piksel kutusunun boyutu

MAX_LIVES = 5           # Bir oyunda ulaşılabilecek en fazla can
INVULN_FRAMES = 90      # Çarpıldıktan sonra korunma süresi (yaklaşık 1.5 sn @60fps)
SHAKE_FRAMES = 15       # Çarpışmada ekranın sarsılma süresi
GAME_OVER_DELAY = 60    # Oyun bitince yeniden başlatmanın beklenmesi gereken süre (~1 sn)
POWER_FRAMES = 300      # Güçlendirmenin süresi (yaklaşık 5 sn)
BIOME_LEN = 1000        # Her bölüm kaç puan sürer
MILESTONE_STEP = 500    # Bu puan aralığında onay sesi çalar
MESSAGE_FRAMES = 150    # Bilgi yazılarının ekranda kalma süresi
MOUNTAIN_CYCLE = WIDTH + 200
DECOR_COUNT = 7         # Ekranda aynı anda kayan dekor sayısı
DECOR_SPACING = 150     # Dekorlar arası yatay mesafe

SETTINGS_FILE = "settings.json"
HIGHSCORE_FILE = "highscores.json"
TOP_N = 5               # Yüksek skor tablosunda tutulan kayıt sayısı

DEFAULT_SETTINGS = {
    "difficulty": 1,            # 0: Kolay, 1: Normal, 2: Zor
    "sfx_volume": 0.6,          # Ses efektleri (0.0 - 1.0)
    "music_volume": 0.25,       # Arka plan müziği (0.0 - 1.0)
    "jump_key": "SPACE",        # Zıplama tuşu (pygame Zero tuş adı)
    "pause_key": "P",           # Duraklatma tuşu
}

DIFFICULTIES = [
    {"name": "Kolay", "lives": 5, "speed_mul": 0.85, "gap_mul": 1.3},
    {"name": "Normal", "lives": 3, "speed_mul": 1.0, "gap_mul": 1.0},
    {"name": "Zor", "lives": 3, "speed_mul": 1.2, "gap_mul": 0.75},
]

# Bölümler: her BIOME_LEN puanda sırayla değişir
BIOMES = [
    {"name": "Çöl", "bird_chance": 0.15, "group_chance": 0.1,
     "tint": (214, 205, 185), "decor": "rock", "bump": "dot",
     "mountain_mul": 0.6, "fog": False},
    {"name": "Gece Ormanı", "bird_chance": 0.15, "group_chance": 0.6,
     "tint": (160, 170, 160), "decor": "tree", "bump": "line",
     "mountain_mul": 0.8, "fog": False},
    {"name": "Dağlık Bölge", "bird_chance": 0.5, "group_chance": 0.2,
     "tint": (185, 190, 200), "decor": "none", "bump": "line",
     "mountain_mul": 1.5, "fog": False},
    {"name": "Sis Vadisi", "bird_chance": 0.3, "group_chance": 0.35,
     "tint": (205, 208, 208), "decor": "none", "bump": "line",
     "mountain_mul": 0.5, "fog": True},
]

# Görevler: type = ölçülen değer, reward = tamamlanınca verilen ödül
MISSIONS = [
    {"text": "500 puana ulaş", "type": "score", "target": 500, "reward": "score"},
    {"text": "3 kuşun üstünden atla", "type": "birds", "target": 3, "reward": "life"},
    {"text": "2 yıldız topla", "type": "stars", "target": 2, "reward": "shield"},
    {"text": "10 kaktüsün üstünden atla", "type": "cacti", "target": 10, "reward": "score"},
    {"text": "1500 puana ulaş", "type": "score", "target": 1500, "reward": "life"},
]

# Soluk, gri tonlar (renkli değil)
DAY_BG = (200, 200, 195)
DAY_FG = (90, 90, 88)
NIGHT_BG = (70, 70, 68)
NIGHT_FG = (150, 150, 148)
DINO_COLOR = (105, 105, 100)
CACTUS_COLOR = (120, 120, 110)
BIRD_COLOR = (115, 110, 105)
STAR_COLOR = (170, 165, 120)
SHIELD_COLOR = (105, 115, 125)
HEART_COLOR = (140, 90, 90)
POWER_JUMP_COLOR = (130, 130, 125)
POWER_SLOW_COLOR = (100, 110, 115)
DUST_COLOR = (150, 150, 145)
TEXT_COLOR = (60, 60, 58)

# Kaba piksel haritaları. '#' dolu piksel, 'o' göz, '.' boş.
DINO_RUN_A = [
    "........##",
    "......###o",
    ".....#####",
    "....######",
    "#..#######",
    "##.#######",
    "#########.",
    ".########.",
    "..######..",
    "..####....",
    "..#..#....",
    "..#..#....",
]
DINO_RUN_B = DINO_RUN_A[:10] + [
    "..##.#....",
    "..#...#...",
]
DINO_DUCK = [
    "...........####",
    "....##########o",
    "..###########.",
]
HEART_MAP = [
    "##.##",
    "#####",
    ".###.",
    "..#..",
]
DINO_RUN_W = 10 * PIXEL
DINO_RUN_H = 12 * PIXEL
DUCK_W = 15 * PIXEL
DUCK_H = 3 * PIXEL
HEART_PX = 3
HEART_W = 5 * HEART_PX
HEART_H = 4 * HEART_PX


# ---------- AYARLAR VE YÜKSEK SKORLAR ----------
def load_settings():
    data = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            data.update(loaded)
        data["difficulty"] = max(0, min(len(DIFFICULTIES) - 1, int(data["difficulty"])))
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return data


def save_settings():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
    except OSError:
        pass   # Dosya yazılamazsa oyun yine çalışsın


def load_highscores():
    try:
        with open(HIGHSCORE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [e for e in data if isinstance(e, dict) and "score" in e][:TOP_N]
    except (OSError, ValueError, TypeError):
        return []


def save_highscores(entries):
    try:
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def add_highscore(entries, score_value):
    # Yeni skoru ekler, tabloyu sıralar ve ilk TOP_N kaydı döndürür
    new_entries = entries + [{"score": score_value,
                              "date": datetime.date.today().isoformat()}]
    new_entries.sort(key=lambda e: e["score"], reverse=True)
    return new_entries[:TOP_N]


settings = load_settings()
save_settings()                     # Dosya yoksa varsayılanlarla oluşturulur
SFX_VOLUME = settings["sfx_volume"]
MUSIC_VOLUME = settings["music_volume"]

highscores = load_highscores()
best_score = highscores[0]["score"] if highscores else 0

# ---------- DURUM DEĞİŞKENLERİ ----------
state = "menu"          # "menu" veya "play"
menu_index = settings["difficulty"]

dino_y = GROUND_Y
dino_vy = 0
ducking = False
dino_dead = False       # Oyun bitince düşme animasyonu
death_vy = 0
obstacles = []
stars = []
shields = []
hearts = []
powerups = []
particles = []
clouds = []
mountains = []
bumps = []
score = 0.0
speed = 6
spawn_timer = 60
star_timer = 120
shield_timer = 1200
heart_timer = 1500
powerup_timer = 1800
has_shield = False
lives = 3               # Oyuncunun canı
invuln_timer = 0        # Kalan korunma karesi
shake_timer = 0         # Kalan sarsılma karesi
shake_dx = 0
shake_dy = 0
paused = False
game_over = False
game_over_timer = 0     # Oyun bitince geri sayım (boşluk tuşunu kilitler)
new_record = False      # Bu oyunda rekor kırıldı mı
frame = 0
night_mix = 0.0         # 0 = gündüz, 1 = gece (yavaşça geçiş yapar)
next_milestone = MILESTONE_STEP

active_power = None     # None, "jump" veya "slow"
power_timer = 0
birds_passed = 0
cacti_passed = 0
stars_collected = 0
mission_done = [False] * len(MISSIONS)
mission_msg = ""
mission_msg_timer = 0
biome_index = 0
biome_msg = ""
biome_msg_timer = 0
biome_tint = BIOMES[0]["tint"]   # Bölüm renginin yavaş geçişi için anlık değer
decor = []                       # Arka plandaki ağaç, kaya vb. öğeler


# ---------- SES DOSYALARI ----------
# Sesler programla üretilip sounds klasörüne yazılır.
SOUND_DIR = "sounds"
MUSIC_DIR = "music"


def make_wav(name, f0, f1, dur, wave_type="square", vol=0.35):
    os.makedirs(SOUND_DIR, exist_ok=True)
    path = os.path.join(SOUND_DIR, name + ".wav")
    if os.path.exists(path):
        return
    rate = 22050
    n = int(rate * dur)
    phase = 0.0
    data = bytearray()
    for i in range(n):
        t = i / n
        freq = f0 + (f1 - f0) * t
        phase += freq / rate
        if wave_type == "square":
            s = 1.0 if math.sin(2 * math.pi * phase) >= 0 else -1.0
        elif wave_type == "noise":
            s = random.uniform(-1, 1)
        else:
            s = math.sin(2 * math.pi * phase)
        s = max(-1.0, min(1.0, s * (1 - t) * vol))   # sonda sesi azaltır
        data += struct.pack("<h", int(s * 32767))
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(data))


def make_music():
    # Basit, döngüye uygun bir arpej üretir (music/bgm.wav)
    os.makedirs(MUSIC_DIR, exist_ok=True)
    path = os.path.join(MUSIC_DIR, "bgm.wav")
    if os.path.exists(path):
        return
    rate = 22050
    notes = [262, 330, 392, 330, 294, 349, 440, 349]   # Hz
    note_dur = 0.25
    data = bytearray()
    phase = 0.0
    for freq in notes:
        n = int(rate * note_dur)
        for i in range(n):
            phase += freq / rate
            s = 1.0 if math.sin(2 * math.pi * phase) >= 0 else -1.0
            env = 1 - (i / n) * 0.6                     # hafif sönen nota
            data += struct.pack("<h", int(s * env * 0.25 * 32767))
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(data))


make_wav("jump", 300, 900, 0.18, "square")
make_wav("score", 1200, 1800, 0.12, "square")
make_wav("shield", 400, 800, 0.3, "sine")
make_wav("hit", 300, 40, 0.5, "noise")
make_wav("heart", 700, 1100, 0.2, "sine")
make_wav("milestone", 800, 1200, 0.15, "sine")
make_wav("power", 500, 1000, 0.25, "sine")
make_music()


def set_volumes():
    # Ses efektleri ve müzik seviyesini ayarlar (ses cihazı yoksa sessizce geçer)
    for name in ["jump", "score", "shield", "hit", "heart", "milestone", "power"]:
        try:
            getattr(sounds, name).set_volume(SFX_VOLUME)
        except Exception:
            pass
    try:
        music.set_volume(MUSIC_VOLUME)
        music.play("bgm")
    except Exception:
        pass


def play(name):
    try:
        getattr(sounds, name).play()
    except Exception:
        pass   # Ses cihazı yoksa oyun yine çalışsın


set_volumes()


# ---------- YARDIMCI FONKSİYONLAR ----------
def rect(x, y, w, h):
    # filled_rect için Rect nesnesi üretir. Ekran sarsıntısını burada uygular.
    return Rect(int(x + shake_dx), int(y + shake_dy), int(w), int(h))


def lerp_color(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def make_decor():
    return [{"x": i * DECOR_SPACING + random.randint(0, 50),
             "h": random.randint(30, 60)} for i in range(DECOR_COUNT)]


def is_night():
    # Her 500 puanda gündüz/gece hedefi değişir (renkler yavaşça geçer)
    return (int(score) // 500) % 2 == 1


def dino_box():
    # Dinozorun çarpışma kutusu (x, y, genişlik, yükseklik)
    if ducking:
        return (DINO_X, dino_y - DUCK_H, DUCK_W, DUCK_H)
    return (DINO_X, dino_y - DINO_RUN_H, DINO_RUN_W, DINO_RUN_H)


def overlap(a, b):
    return (a[0] < b[0] + b[2] and a[0] + a[2] > b[0] and
            a[1] < b[1] + b[3] and a[1] + a[3] > b[1])


def spawn_gap():
    # Skor arttıkça ve zorluğa göre engeller daha sık gelir
    diff = DIFFICULTIES[settings["difficulty"]]
    low = max(30, 50 - int(score) // 200)
    high = max(50, 100 - int(score) // 100)
    return max(15, int(random.randint(low, high) * diff["gap_mul"]))


def spawn_obstacle():
    biome = BIOMES[biome_index]
    if score >= 300 and random.random() < biome["bird_chance"]:
        # Kuş: üç farklı yükseklikte uçabilir
        #  - alçak kuş: zıplamak gerekir
        #  - orta kuş: eğilmek gerekir
        #  - yüksek kuş: altından koşarak geçilir
        bird_y = random.choice([GROUND_Y - 40, GROUND_Y - 60, GROUND_Y - 100])
        obstacles.append({"kind": "bird", "x": WIDTH + 20,
                          "y": bird_y, "w": 40, "h": 24})
    else:
        # Kaktüs: skor 150'den sonra bölüme göre gruplar halinde gelebilir
        count = 1
        if score >= 150 and random.random() < biome["group_chance"]:
            count = random.choice([2, 3])
        w = random.choice([20, 28])
        for i in range(count):
            h = random.choice([36, 48, 60])
            obstacles.append({"kind": "cactus", "x": WIDTH + 20 + i * 32,
                              "y": GROUND_Y - h, "w": w, "h": h})


def start_shake():
    global shake_timer
    shake_timer = SHAKE_FRAMES


def spawn_particles(x, y, color, count=8, spread=3, up_only=False):
    for _ in range(count):
        vy = random.uniform(-spread, 0) if up_only else random.uniform(-spread, spread)
        particles.append({"x": x, "y": y,
                          "vx": random.uniform(-spread, spread),
                          "vy": vy,
                          "life": random.randint(15, 30),
                          "color": color})


def update_particles():
    global particles
    for p in particles:
        p["vy"] += 0.25
        p["x"] += p["vx"] - speed * 0.3      # Parçacıklar dünyayla birlikte kayar
        p["y"] += p["vy"]
        p["life"] -= 1
    particles = [p for p in particles if p["life"] > 0]


def get_progress(kind):
    values = {"score": int(score), "birds": birds_passed,
              "stars": stars_collected, "cacti": cacti_passed}
    return values[kind]


def apply_reward(reward):
    global score, lives, has_shield
    if reward == "score":
        score += 100
    elif reward == "life":
        lives = min(lives + 1, MAX_LIVES)
    elif reward == "shield":
        has_shield = True


def current_mission_text():
    for i, m in enumerate(MISSIONS):
        if not mission_done[i]:
            progress = min(get_progress(m["type"]), m["target"])
            return f"Görev: {m['text']} ({progress}/{m['target']})"
    return "Tüm görevler tamamlandı!"


def start_game():
    global state
    state = "play"
    reset()


def reset():
    global dino_y, dino_vy, ducking, dino_dead, death_vy, obstacles, stars, shields, hearts
    global powerups, particles, clouds, mountains, bumps
    global score, speed, spawn_timer, star_timer, shield_timer, heart_timer, powerup_timer
    global has_shield, game_over, frame, lives, invuln_timer, shake_timer
    global paused, game_over_timer, new_record, night_mix, next_milestone
    global active_power, power_timer, birds_passed, cacti_passed, stars_collected
    global mission_done, mission_msg, mission_msg_timer
    global biome_index, biome_msg, biome_msg_timer, biome_tint, decor

    diff = DIFFICULTIES[settings["difficulty"]]
    dino_y = GROUND_Y
    dino_vy = 0
    ducking = False
    dino_dead = False
    death_vy = 0
    obstacles = []
    stars = []
    shields = []
    hearts = []
    powerups = []
    particles = []
    bumps = [random.randint(0, WIDTH) for _ in range(12)]
    clouds = [{"x": random.randint(0, WIDTH), "y": random.randint(40, 130),
               "w": random.randint(50, 90)} for _ in range(4)]
    mountains = [{"x": i * 200, "w": 180, "h": random.randint(60, 110)} for i in range(5)]
    score = 0.0
    speed = 6
    spawn_timer = 60
    star_timer = 120
    shield_timer = 1200
    heart_timer = 1500
    powerup_timer = 1800
    has_shield = False
    lives = diff["lives"]
    invuln_timer = 0
    shake_timer = 0
    paused = False
    game_over = False
    game_over_timer = 0
    new_record = False
    frame = 0
    night_mix = 0.0
    next_milestone = MILESTONE_STEP
    active_power = None
    power_timer = 0
    birds_passed = 0
    cacti_passed = 0
    stars_collected = 0
    mission_done = [False] * len(MISSIONS)
    mission_msg = ""
    mission_msg_timer = 0
    biome_index = 0
    biome_msg = ""
    biome_msg_timer = 0
    biome_tint = BIOMES[0]["tint"]
    decor = make_decor()


# ---------- OYUN MANTIĞI ----------
def update():
    global dino_y, dino_vy, ducking, dino_dead, death_vy, obstacles, stars, shields, hearts
    global powerups, bumps, clouds, mountains, decor, biome_tint
    global score, speed, spawn_timer, star_timer, shield_timer, heart_timer, powerup_timer
    global has_shield, game_over, frame, best_score, highscores, lives
    global invuln_timer, shake_timer, game_over_timer, new_record
    global active_power, power_timer, birds_passed, cacti_passed, stars_collected
    global mission_msg, mission_msg_timer, biome_index, biome_msg, biome_msg_timer
    global night_mix, next_milestone

    if state == "menu" or paused:
        return

    update_particles()

    if game_over:
        if game_over_timer > 0:
            game_over_timer -= 1
        # Ölüm animasyonu: dinozor zıplayıp yere düşer
        if dino_dead:
            death_vy += GRAVITY
            dino_y += death_vy
            if dino_y >= GROUND_Y:
                dino_y = GROUND_Y
                death_vy = 0
                dino_dead = False
        return

    diff = DIFFICULTIES[settings["difficulty"]]
    frame += 1
    base_speed = min(6 + score / 100, 14)     # Puan arttıkça hızlanır
    speed = base_speed * diff["speed_mul"]
    if active_power == "slow":
        speed *= 0.6                           # Yavaşlatılmış zaman
    score += 0.2

    if invuln_timer > 0:
        invuln_timer -= 1
    if shake_timer > 0:
        shake_timer -= 1
    if mission_msg_timer > 0:
        mission_msg_timer -= 1
    if biome_msg_timer > 0:
        biome_msg_timer -= 1
    if power_timer > 0:
        power_timer -= 1
        if power_timer <= 0:
            active_power = None

    # Bölüm değişimi
    idx = (int(score) // BIOME_LEN) % len(BIOMES)
    if idx != biome_index:
        biome_index = idx
        biome_msg = BIOMES[idx]["name"]
        biome_msg_timer = MESSAGE_FRAMES

    # Her 500 puanda onay sesi
    if int(score) >= next_milestone:
        next_milestone += MILESTONE_STEP
        play("milestone")

    # Gündüz/gece renklerinin yavaş geçişi
    target = 1.0 if is_night() else 0.0
    night_mix += (target - night_mix) * 0.02

    # Bölüm rengi yavaşça hedefe kayar
    biome_tint = lerp_color(biome_tint, BIOMES[biome_index]["tint"], 0.02)

    # Dinozorun zıplama fiziği
    was_airborne = dino_y < GROUND_Y
    dino_vy += GRAVITY
    dino_y += dino_vy
    if dino_y >= GROUND_Y:
        dino_y = GROUND_Y
        dino_vy = 0
        if was_airborne:
            spawn_particles(DINO_X + DINO_RUN_W // 2, GROUND_Y, DUST_COLOR, 6, 2, up_only=True)

    # Aşağı tuşu basılıyken ve yerdeyken eğil
    ducking = bool(keyboard.down) and dino_y == GROUND_Y

    # Zemin çizgileri kayar
    bumps = [(x - speed) % WIDTH for x in bumps]

    # Arka plan katmanları (paralaks)
    for c in clouds:
        c["x"] -= speed * 0.2
        if c["x"] + c["w"] < 0:
            c["x"] = WIDTH + random.randint(0, 200)
            c["y"] = random.randint(40, 130)
    for m in mountains:
        m["x"] -= speed * 0.4
        if m["x"] + m["w"] < 0:
            m["x"] += MOUNTAIN_CYCLE

    # Dekorlar ön plandaki katmanlardan yavaş kayar
    for d in decor:
        d["x"] -= speed * 0.5
        if d["x"] < -40:
            d["x"] += DECOR_COUNT * DECOR_SPACING

    # Kaktüs ve kuş üretimi
    spawn_timer -= 1
    if spawn_timer <= 0:
        spawn_obstacle()
        spawn_timer = spawn_gap()
    for o in obstacles:
        o["x"] -= speed

    # Geçilen engelleri say (görevler için)
    for o in obstacles:
        if not o.get("passed") and o["x"] + o["w"] < DINO_X:
            o["passed"] = True
            if o["kind"] == "bird":
                birds_passed += 1
            else:
                cacti_passed += 1
    obstacles = [o for o in obstacles if o["x"] + o["w"] > -10]

    # Yıldız üretimi (bonus)
    star_timer -= 1
    if star_timer <= 0:
        stars.append({"x": WIDTH + 20, "y": random.randint(190, 250)})
        star_timer = random.randint(120, 240)
    for s in stars:
        s["x"] -= speed

    # Kalkan üretimi (bonus)
    shield_timer -= 1
    if shield_timer <= 0:
        shields.append({"x": WIDTH + 20, "y": random.randint(190, 250)})
        shield_timer = random.randint(900, 1500)
    for k in shields:
        k["x"] -= speed

    # Kalp üretimi (bonus, +1 can)
    heart_timer -= 1
    if heart_timer <= 0:
        hearts.append({"x": WIDTH + 20, "y": random.randint(190, 250)})
        heart_timer = random.randint(1200, 2000)
    for h in hearts:
        h["x"] -= speed

    # Güçlendirme üretimi
    powerup_timer -= 1
    if powerup_timer <= 0:
        powerups.append({"x": WIDTH + 20, "y": random.randint(190, 250),
                         "kind": random.choice(["jump", "slow"])})
        powerup_timer = random.randint(1800, 2600)
    for p in powerups:
        p["x"] -= speed

    d = dino_box()

    # Yıldız toplama: +50 puan
    remaining = []
    for s in stars:
        if overlap(d, (s["x"], s["y"], 12, 12)):
            score += 50
            stars_collected += 1
            spawn_particles(s["x"] + 6, s["y"] + 6, STAR_COLOR, 10, 3)
            play("score")
        elif s["x"] > -30:
            remaining.append(s)
    stars = remaining

    # Kalkan toplama
    remaining = []
    for k in shields:
        if overlap(d, (k["x"], k["y"], 12, 12)):
            has_shield = True
            play("shield")
        elif k["x"] > -30:
            remaining.append(k)
    shields = remaining

    # Kalp toplama: +1 can (en fazla MAX_LIVES)
    remaining = []
    for h in hearts:
        if overlap(d, (h["x"], h["y"], HEART_W, HEART_H)):
            lives = min(lives + 1, MAX_LIVES)
            spawn_particles(h["x"] + HEART_W // 2, h["y"] + HEART_H // 2, HEART_COLOR, 12, 3)
            play("heart")
        elif h["x"] > -30:
            remaining.append(h)
    hearts = remaining

    # Güçlendirme toplama
    remaining = []
    for p in powerups:
        if overlap(d, (p["x"], p["y"], 12, 12)):
            active_power = p["kind"]
            power_timer = POWER_FRAMES
            spawn_particles(p["x"] + 6, p["y"] + 6, POWER_JUMP_COLOR, 10, 3)
            play("power")
        elif p["x"] > -30:
            remaining.append(p)
    powerups = remaining

    # Engel çarpışması (korunma süresindeyken atlanır)
    if invuln_timer <= 0:
        d = dino_box()
        for o in obstacles:
            if overlap(d, (o["x"], o["y"], o["w"], o["h"])):
                obstacles.remove(o)          # Çarpılan engel yok olur
                if has_shield:
                    has_shield = False       # Kalkan bu çarpışmayı emer
                    play("shield")
                else:
                    lives -= 1               # Can azalır
                    play("hit")
                    start_shake()
                    invuln_timer = INVULN_FRAMES   # Kısa süre yeniden çarpılmaz
                    if lives <= 0:           # Can kalmadıysa oyun biter
                        lives = 0
                        game_over = True
                        game_over_timer = GAME_OVER_DELAY
                        dino_dead = True
                        death_vy = -10
                        final = int(score)
                        new_record = final > best_score
                        highscores = add_highscore(highscores, final)
                        save_highscores(highscores)
                        best_score = highscores[0]["score"]
                break                        # Aynı karede birden fazla çarpışmayı işleme

    # Görev kontrolü
    for i, m in enumerate(MISSIONS):
        if not mission_done[i] and get_progress(m["type"]) >= m["target"]:
            mission_done[i] = True
            apply_reward(m["reward"])
            mission_msg = "GÖREV TAMAM: " + m["text"]
            mission_msg_timer = MESSAGE_FRAMES
            play("score")


# ---------- ÇİZİM (KABA PİKSEL) ----------
def draw_map(rows, x, y, color, eye_color, px=PIXEL):
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "#":
                col = color
            elif ch == "o":
                col = eye_color
            else:
                continue
            screen.draw.filled_rect(rect(x + c * px, y + r * px, px, px), col)


def draw_dino(fg):
    # Korunma süresinde dinozor yanıp söner (oyun bittiğinde yanıp sönmez)
    if invuln_timer > 0 and not game_over and (invuln_timer // 5) % 2 == 0:
        return

    if ducking:
        draw_map(DINO_DUCK, DINO_X, dino_y - DUCK_H, DINO_COLOR, TEXT_COLOR)
    elif dino_y < GROUND_Y:
        # Havadayken sabit bir kare (koşma animasyonu dönmez)
        draw_map(DINO_RUN_A, DINO_X, dino_y - DINO_RUN_H, DINO_COLOR, TEXT_COLOR)
    else:
        rows = DINO_RUN_A if (frame // 6) % 2 == 0 else DINO_RUN_B
        draw_map(rows, DINO_X, dino_y - DINO_RUN_H, DINO_COLOR, TEXT_COLOR)


def draw_bird(o):
    x, y = o["x"], o["y"]
    screen.draw.filled_rect(rect(x + 6, y + 6, 30, 12), BIRD_COLOR)       # gövde
    screen.draw.filled_rect(rect(x + 26, y + 2, 12, 8), BIRD_COLOR)       # kafa
    wing_y = y if (frame // 8) % 2 == 0 else y + 16                       # kanat çırpma
    screen.draw.filled_rect(rect(x + 10, wing_y, 14, 6), BIRD_COLOR)


def draw_cactus(o):
    x, y, w, h = o["x"], o["y"], o["w"], o["h"]
    screen.draw.filled_rect(rect(x, y, w, h), CACTUS_COLOR)
    screen.draw.filled_rect(rect(x - 6, y + h // 3, 6, h // 2), CACTUS_COLOR)
    screen.draw.filled_rect(rect(x + w, y + h // 4, 8, h // 3), CACTUS_COLOR)


def draw_cloud(c, col):
    x, y, w = c["x"], c["y"], c["w"]
    screen.draw.filled_rect(rect(x, y, w, 10), col)
    screen.draw.filled_rect(rect(x + w // 4, y - 8, w // 2, 10), col)


def draw_mountain(m, col):
    # Basamaklı dağ silueti (yükseklik bölgeye göre değişir)
    x, w = m["x"], m["w"]
    h = m["h"] * BIOMES[biome_index]["mountain_mul"]
    for i in range(4):
        inset = i * (w // 8)
        top = GROUND_Y - h + i * (h // 4)
        screen.draw.filled_rect(rect(x + inset, top, w - 2 * inset, GROUND_Y - top), col)


def draw_decor(fg, kind):
    for d in decor:
        x, h = d["x"], d["h"]
        if kind == "rock":
            screen.draw.filled_rect(rect(x, GROUND_Y - h // 2, 18, h // 2), fg)
        elif kind == "tree":
            screen.draw.filled_rect(rect(x + 6, GROUND_Y - h // 2, 6, h // 2), fg)
            screen.draw.filled_circle((int(x + 9 + shake_dx), int(GROUND_Y - h // 2 - 10 + shake_dy)), 12, fg)


def draw_fog(bg, fg):
    # Sis bantları yavaşça sağa doğru kayar
    fog_col = lerp_color(bg, fg, 0.15)
    for i in range(3):
        fx = (frame * speed * 0.3 + i * 280) % (WIDTH + 300) - 150
        screen.draw.filled_rect(rect(fx, 120 + i * 70, 220, 10), fog_col)


def draw_hearts():
    # Canları HUD'da kalp olarak göster
    for i in range(lives):
        draw_map(HEART_MAP, 20 + i * (HEART_W + 8), 20, HEART_COLOR, HEART_COLOR, HEART_PX)


def draw_powerups():
    for p in powerups:
        col = POWER_JUMP_COLOR if p["kind"] == "jump" else POWER_SLOW_COLOR
        screen.draw.filled_rect(rect(p["x"], p["y"], 12, 12), col)
        letter = "Z" if p["kind"] == "jump" else "Y"
        screen.draw.text(letter, center=(p["x"] + 6 + shake_dx, p["y"] + 6 + shake_dy),
                         fontsize=16, color=DAY_BG)


def draw_particles():
    for p in particles:
        screen.draw.filled_rect(rect(p["x"], p["y"], 3, 3), p["color"])


def draw_menu():
    screen.fill(DAY_BG)
    screen.draw.text(TITLE, center=(WIDTH // 2, 60), fontsize=50, color=TEXT_COLOR)

    # Sol sütun: zorluk seçimi
    left_x = WIDTH // 2 - 200
    screen.draw.text("Zorluk seç:", topleft=(left_x, 110), fontsize=26, color=TEXT_COLOR)
    for i, d in enumerate(DIFFICULTIES):
        marker = ">" if i == menu_index else " "
        color = SHIELD_COLOR if i == menu_index else TEXT_COLOR
        screen.draw.text(f"{marker} {d['name']}", topleft=(left_x, 150 + i * 34),
                         fontsize=28, color=color)

    # Sağ sütun: yüksek skorlar (alt alta binmemesi için ayrı sütunda)
    right_x = WIDTH // 2 + 40
    screen.draw.text("Yüksek Skorlar", topleft=(right_x, 110), fontsize=26, color=TEXT_COLOR)
    if highscores:
        for i, e in enumerate(highscores):
            screen.draw.text(f"{i + 1}. {e['score']:05d}   {e.get('date', '')}",
                             topleft=(right_x, 150 + i * 26), fontsize=18, color=TEXT_COLOR)
    else:
        screen.draw.text("Henüz kayıt yok", topleft=(right_x, 150), fontsize=18, color=TEXT_COLOR)

    # Alt bilgiler
    screen.draw.text("Zıpla: boşluk   Eğil: aşağı   Duraklat: P",
                     center=(WIDTH // 2, HEIGHT - 45), fontsize=18, color=TEXT_COLOR)
    screen.draw.text("YUKARI/AŞAĞI: seç    ENTER: başla",
                     center=(WIDTH // 2, HEIGHT - 20), fontsize=18, color=TEXT_COLOR)


def draw():
    global shake_dx, shake_dy

    if state == "menu":
        draw_menu()
        return

    # Sarsıntı ofseti (ekran titremesi)
    if shake_timer > 0:
        shake_dx = random.randint(-3, 3)
        shake_dy = random.randint(-3, 3)
    else:
        shake_dx = 0
        shake_dy = 0

    biome = BIOMES[biome_index]
    base_bg = lerp_color(DAY_BG, NIGHT_BG, night_mix)
    tint = lerp_color(biome_tint, NIGHT_BG, night_mix)
    bg = lerp_color(base_bg, tint, 0.5)
    fg = lerp_color(DAY_FG, NIGHT_FG, night_mix)
    cloud_col = lerp_color(bg, fg, 0.12)
    mountain_col = lerp_color(bg, fg, 0.22)

    screen.fill(bg)

    # Arka plan katmanları
    for c in clouds:
        draw_cloud(c, cloud_col)
    for m in mountains:
        draw_mountain(m, mountain_col)
    draw_decor(fg, biome["decor"])
    if biome["fog"]:
        draw_fog(bg, fg)

    # Zemin
    screen.draw.line((0 + shake_dx, GROUND_Y + shake_dy), (WIDTH + shake_dx, GROUND_Y + shake_dy), fg)
    for bx in bumps:
        if biome["bump"] == "dot":
            screen.draw.filled_rect(rect(int(bx), GROUND_Y + 8, 3, 3), fg)
        else:
            screen.draw.line((int(bx) + shake_dx, GROUND_Y + 8 + shake_dy),
                             (int(bx) + 12 + shake_dx, GROUND_Y + 8 + shake_dy), fg)

    # Bonuslar
    for s in stars:
        screen.draw.filled_rect(rect(s["x"], s["y"], 12, 12), STAR_COLOR)
    for k in shields:
        screen.draw.filled_rect(rect(k["x"], k["y"], 12, 12), SHIELD_COLOR)
    for h in hearts:
        draw_map(HEART_MAP, h["x"], h["y"], HEART_COLOR, HEART_COLOR, HEART_PX)
    draw_powerups()

    # Parçacıklar
    draw_particles()

    # Engeller
    for o in obstacles:
        if o["kind"] == "cactus":
            draw_cactus(o)
        else:
            draw_bird(o)

    # Dinozor
    draw_dino(fg)

    # Skor ve bilgiler
    screen.draw.text(f"{int(score):05d}", topright=(WIDTH - 20, 20), fontsize=32, color=TEXT_COLOR)
    screen.draw.text(f"HI {best_score:05d}", topright=(WIDTH - 20, 56), fontsize=24, color=TEXT_COLOR)
    screen.draw.text(biome["name"], topright=(WIDTH - 20, 88), fontsize=20, color=TEXT_COLOR)
    draw_hearts()
    if has_shield:
        screen.draw.text("KALKAN", topleft=(20, 52), fontsize=26, color=SHIELD_COLOR)
    if active_power:
        name = "ZIPLAMA" if active_power == "jump" else "YAVAS ZAMAN"
        secs = power_timer // 60 + 1
        screen.draw.text(f"{name} {secs}sn", topleft=(20, 84), fontsize=22, color=TEXT_COLOR)
    screen.draw.text(current_mission_text(), topleft=(20, 116), fontsize=20, color=TEXT_COLOR)

    # Bilgi mesajları
    if mission_msg_timer > 0:
        screen.draw.text(mission_msg, center=(WIDTH // 2, 60), fontsize=24, color=TEXT_COLOR)
    if biome_msg_timer > 0:
        screen.draw.text(f"BÖLÜM: {biome_msg}", center=(WIDTH // 2, 96), fontsize=24, color=TEXT_COLOR)

    # Duraklatma ekranı
    if paused and not game_over:
        screen.draw.text("DURAKLATILDI", center=(WIDTH // 2, HEIGHT // 2), fontsize=44, color=TEXT_COLOR)
        screen.draw.text(f"Devam etmek için {settings['pause_key']} tuşuna bas",
                         center=(WIDTH // 2, HEIGHT // 2 + 40), fontsize=24, color=TEXT_COLOR)

    # Oyun bitti ekranı
    if game_over and not dino_dead:
        screen.draw.text("OYUN BİTTİ", center=(WIDTH // 2, HEIGHT // 2 - 40), fontsize=44, color=TEXT_COLOR)
        if new_record:
            screen.draw.text("Yeni rekor!", center=(WIDTH // 2, HEIGHT // 2), fontsize=28, color=TEXT_COLOR)
        else:
            screen.draw.text("Skor kaydedildi", center=(WIDTH // 2, HEIGHT // 2), fontsize=28, color=TEXT_COLOR)
        if game_over_timer <= 0:
            screen.draw.text("Tekrar: boşluk   Ana menü: ESC",
                             center=(WIDTH // 2, HEIGHT // 2 + 40), fontsize=24, color=TEXT_COLOR)


def on_key_down(key):
    global dino_vy, paused, state, menu_index

    jump_key = getattr(keys, settings["jump_key"], keys.SPACE)
    pause_key = getattr(keys, settings["pause_key"], keys.P)

    # Menü girişleri
    if state == "menu":
        if key == keys.UP:
            menu_index = (menu_index - 1) % len(DIFFICULTIES)
        elif key == keys.DOWN:
            menu_index = (menu_index + 1) % len(DIFFICULTIES)
        elif key in (keys.RETURN, jump_key):
            settings["difficulty"] = menu_index
            save_settings()
            start_game()
        return

    # Oyun içi girişler
    if key == keys.ESCAPE:
        state = "menu"
        menu_index = settings["difficulty"]
        return

    if key == pause_key:
        if not game_over:
            paused = not paused
        return

    if key == jump_key:
        if game_over:
            if game_over_timer <= 0:
                reset()
        elif paused:
            return
        elif dino_y == GROUND_Y:
            # Hızlı zıplama gücü aktifse daha yükseğe zıplar
            dino_vy = JUMP_SPEED * (1.2 if active_power == "jump" else 1.0)
            play("jump")


reset()
