"""
Реалізація потокового шифру Струмок (Strumok-256 / Strumok-512)

Реалізація виконана відповідно до стандарту ДСТУ 8845-2019.
"""

import re
import time

MASK64 = 0xFFFFFFFFFFFFFFFF

#Базові операції: XOR, додавання по модулю 2^64, побітове заперечення.
def add64(a, b):
    return (a + b) & MASK64


def xor(a, b):
    return (a ^ b) & MASK64


def not64(x):
    return (~x) & MASK64

# Функція FSM зі стандарту
def fsm(x, y, z):
    return xor(add64(x, y), z)

#Завантаження наданих таблиць:
# T0-T7 для нелінійного перетворення T,
#strumok_alpha для множення на альфа
#strumok_alphainv для множення на альфа^-1
def load_table(name):
    with open("strumok_tables.c", "r", encoding="utf-8") as f:
        text = f.read()

    pattern = rf"const uint64_t {name}\[256\]\s*=\s*\{{(.*?)\}};"
    match = re.search(pattern, text, re.S)

    if not match:
        raise ValueError(f"Table {name} not found in strumok_tables.c")

    block = match.group(1)
    values = re.findall(r"0x[0-9a-fA-F]+ULL", block)
    values = [int(x.replace("ULL", ""), 16) for x in values]

    if len(values) != 256:
        raise ValueError(f"Table {name} has {len(values)} values instead of 256")

    return values


strumok_T0 = load_table("strumok_T0")
strumok_T1 = load_table("strumok_T1")
strumok_T2 = load_table("strumok_T2")
strumok_T3 = load_table("strumok_T3")
strumok_T4 = load_table("strumok_T4")
strumok_T5 = load_table("strumok_T5")
strumok_T6 = load_table("strumok_T6")
strumok_T7 = load_table("strumok_T7")

strumok_alpha_mul = load_table("strumok_alpha_mul")
strumok_alphainv_mul = load_table("strumok_alphainv_mul")

#Нелінійне перетворення:
#Вхідне 64бітне слово розбивається на 8 байтів
#І до кожного байта застосовується відповідна таблиця T1,T2...
def transform_T(x):
    return (
        strumok_T0[x & 0xFF]
        ^ strumok_T1[(x >> 8) & 0xFF]
        ^ strumok_T2[(x >> 16) & 0xFF]
        ^ strumok_T3[(x >> 24) & 0xFF]
        ^ strumok_T4[(x >> 32) & 0xFF]
        ^ strumok_T5[(x >> 40) & 0xFF]
        ^ strumok_T6[(x >> 48) & 0xFF]
        ^ strumok_T7[(x >> 56) & 0xFF]
    ) & MASK64


#Множення на альфа і альфа^-1, застосовується при при оновленні LFSR
def mul_alpha(x):
    return (((x << 8) & MASK64) ^ strumok_alpha_mul[(x >> 56) & 0xFF]) & MASK64


def mul_alpha_inv(x):
    return (((x >> 8) & MASK64) ^ strumok_alphainv_mul[x & 0xFF]) & MASK64


# Перетворення hex-рядка на список 64-бітних слів, з порядком від старшого до молодшого слова.
def hex_to_words(hex_string, words_count):
    hex_string = hex_string.replace(" ", "").replace("\n", "").lower()
    if hex_string.startswith("0x"):
        hex_string = hex_string[2:]

    expected_len = words_count * 16
    if len(hex_string) != expected_len:
        raise ValueError(
            f"Expected {expected_len} hex chars, got {len(hex_string)}"
        )

    words = []
    for i in range(words_count):
        part = hex_string[i * 16:(i + 1) * 16]
        words.append(int(part, 16))
    return words


#створення та опис stumok-256 та strumok-512 з ключем та вектором ініціалізації.
class Strumok:
    def __init__(self, key_words, iv_words):
        if len(iv_words) != 4:
            raise ValueError("IV must contain exactly 4 words (256 bits)")

        #створення внутрішнього стану. 
        #16 комірок LFSR і дві FSM
        self.s = [0] * 16
        self.r1 = 0
        self.r2 = 0

        if len(key_words) == 4:
            self.mode = 256
            self.init_256(key_words, iv_words)
        elif len(key_words) == 8:
            self.mode = 512
            self.init_512(key_words, iv_words)
        else:
            raise ValueError("Key must contain 4 words (256) or 8 words (512)")

    #Ініціалізація для strumok_256. Формули LFSR взяті із стандарту.
    def init_256(self, key, iv):
        K3, K2, K1, K0 = key
        IV3, IV2, IV1, IV0 = iv

        self.s[15] = not64(K0)
        self.s[14] = K1
        self.s[13] = not64(K2)
        self.s[12] = K3
        self.s[11] = K0
        self.s[10] = not64(K1)
        self.s[9] = K2
        self.s[8] = K3
        self.s[7] = not64(K0)
        self.s[6] = not64(K1)
        self.s[5] = xor(K2, IV3)
        self.s[4] = K3
        self.s[3] = xor(K0, IV2)
        self.s[2] = xor(K1, IV1)
        self.s[1] = K2
        self.s[0] = xor(K3, IV0)

        self.r1 = 0
        self.r2 = 0

        # За стандартом перед генерацією гами потрібно 32 рази перемішати внутрішній стан.
        for _ in range(32):
            self.next_state(init_mode=True)

        #отримуємо перший робочий стан S0
        self.next_state(init_mode=False)

    #ініціалізація для strumok_512. формули також зі стандарту.
    def init_512(self, key, iv):
        """
        key = [K7, K6, K5, K4, K3, K2, K1, K0]
        iv  = [IV3, IV2, IV1, IV0]
        """
        K7, K6, K5, K4, K3, K2, K1, K0 = key
        IV3, IV2, IV1, IV0 = iv

        self.s[15] = K0
        self.s[14] = not64(K1)
        self.s[13] = K2
        self.s[12] = K3
        self.s[11] = not64(K7)
        self.s[10] = K5
        self.s[9] = not64(K6)
        self.s[8] = xor(K4, IV3)
        self.s[7] = not64(K0)
        self.s[6] = K1
        self.s[5] = xor(K2, IV2)
        self.s[4] = K3
        self.s[3] = xor(K4, IV1)
        self.s[2] = K5
        self.s[1] = K6
        self.s[0] = xor(K7, IV0)

        self.r1 = 0
        self.r2 = 0


        for _ in range(32):
            self.next_state(init_mode=True)

        #отримуємо S0
        self.next_state(init_mode=False)

    #Функція для переходу до наступного стану (оновлюються r1,r2 та 16 комірок LFSR)
    def next_state(self, init_mode=False):
        old_r1 = self.r1
        old_r2 = self.r2
        old_s = self.s[:]

        #оновлення FSM
        new_r2 = transform_T(old_r1)
        new_r1 = add64(old_r2, old_s[13])

        #Обчислення нового значення s15
        new_s15 = xor(xor(mul_alpha(old_s[0]), mul_alpha_inv(old_s[11])), old_s[13])

        #Під час ініціалізації нове значення рахується ще з додатковим замішуванням
        # зі значенням FSM через XOR
        if init_mode:
            new_s15 = xor(new_s15, fsm(old_s[15], old_r1, old_r2))


        #зсув LSFR s[j] <- s[j+1]
        for j in range(15):
            self.s[j] = old_s[j + 1]
        self.s[15] = new_s15 & MASK64

        self.r1 = new_r1 & MASK64
        self.r2 = new_r2 & MASK64


    #Генерація одного 64-бітного слова гамми з внутрішнього стану.
    def strm(self):
        return xor(fsm(self.s[15], self.r1, self.r2), self.s[0])

    #Генерація n-кількості слів для гамми
    def generate_words(self, n):
        out = []
        for _ in range(n):
            out.append(self.strm())
            self.next_state(init_mode=False)
        return out

    #Функція для обрахунку n-байтів гамми для обрахунку швидкості генерації.
    def generate_bytes(self, n_bytes):
        out = bytearray()
        
        #Генеруємо і повертаємо поки не неберемо необхідну кількість байтів.
        while len(out) < n_bytes:
            z = self.strm()
            out.extend(z.to_bytes(8, byteorder="big"))
            self.next_state(init_mode=False)

        return bytes(out[:n_bytes])


#Оцігюємо швидкість генерації гамми.
#Створюємо заданий обсяг даних, і рахуємо швидкість за якою ці байти генеруються.
def speed_test(cipher, total_mb=16):
    total_bytes = total_mb * 1024 * 1024

    start = time.perf_counter()
    cipher.generate_bytes(total_bytes)
    end = time.perf_counter()

    seconds = end - start
    speed = total_mb / seconds

    return seconds, speed


if __name__ == "__main__":
    print("Tables loaded:")
    print()

    # Тест strumok-256 на тестовових векторах
    print("STRUMOK-256 vector test")

    key_hex_256 = (
        "8000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
    )

    iv_hex_256 = (
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
    )

    expected_256 = [
        0xe442d15345dc66ca,
        0xf47d700ecc66408a,
        0xb4cb284b5477e641,
        0xa2afc9092e4124b0,
        0x728e5fa26b11a7d9,
        0xe6a7b9288c68f972,
        0x70eb3606de8ba44c,
        0xaced7956bd3e3de7,
    ]

    key_256 = hex_to_words(key_hex_256, 4)
    iv_256 = hex_to_words(iv_hex_256, 4)

    cipher_256 = Strumok(key_256, iv_256)
    result_256 = cipher_256.generate_words(8)

    print("Expected:")
    for x in expected_256:
        print(f"{x:016x}")

    print("\nResult:")
    for x in result_256:
        print(f"{x:016x}")

    print("\nTest result:")
    print("PASS" if result_256 == expected_256 else "FAIL")

    # Тест strumok-512 на тестовових векторах
    print("STRUMOK-256 vector test")

    key_hex_512 = (
        "8000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
    )

    iv_hex_512 = (
        "0000000000000004"
        "0000000000000003"
        "0000000000000002"
        "0000000000000001"
    )

    expected_512 = [
        0xcca12eae8133aaaa,
        0x528d85507ce8501d,
        0xda83c7fe3e1823f1,
        0x21416ebf63b71a42,
        0x26d76d2bf1a625eb,
        0xeec66ee0cd0b1efc,
        0x02dd68f338a345a8,
        0x47538790a5411adb,
    ]

    key_512 = hex_to_words(key_hex_512, 8)
    iv_512 = hex_to_words(iv_hex_512, 4)

    cipher_512 = Strumok(key_512, iv_512)
    result_512 = cipher_512.generate_words(8)

    print("Expected:")
    for x in expected_512:
        print(f"{x:016x}")

    print("\nResult:")
    for x in result_512:
        print(f"{x:016x}")

    print("\nTest result:")
    print("PASS" if result_512 == expected_512 else "FAIL")

    #перевірка швидкості генерації гамми
    print("Gamma generating speed test")

    cipher_256_bench = Strumok(key_256, iv_256)
    t256, s256 = speed_test(cipher_256_bench, total_mb=16)
    print(f"Strumok-256 gamma generating speed: {t256:.3f} sec, {s256:.2f} MB/s")

    cipher_512_bench = Strumok(key_512, iv_512)
    t512, s512 = speed_test(cipher_512_bench, total_mb=16)
    print(f"Strumok-512 gamma generating speed: {t512:.3f} sec, {s512:.2f} MB/s")