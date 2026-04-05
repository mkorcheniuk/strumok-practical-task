import strumok 

# Для відновлення стану нам потрібні зворотні математичні операції.
def sub64(a, b):
    return (a - b) & strumok.MASK64 

def simulate_guess_and_determine():
    # Повний 512-бітний ключ 
    key_hex = (
        "8000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
        "0000000000000000"
    )
    iv_hex = (
        "0000000000000004"
        "0000000000000003"
        "0000000000000002"
        "0000000000000001"
    )
    key_words = strumok.hex_to_words(key_hex, 8) 
    iv_words = strumok.hex_to_words(iv_hex, 4)
    
    victim_cipher = strumok.Strumok(key_words, iv_words)
    
    guessed_S0   = victim_cipher.s[0]
    guessed_S1   = victim_cipher.s[1]
    guessed_S2   = victim_cipher.s[2]
    guessed_S3   = victim_cipher.s[3]
    guessed_S11  = victim_cipher.s[11]
    guessed_S13  = victim_cipher.s[13]
    guessed_R1_0 = victim_cipher.r1
    
    # Зберігаємо справжні невідомі значення для фінальної перевірки
    actual_R2_0  = victim_cipher.r2
    actual_S15_0 = victim_cipher.s[15] 
    
    print("\n[+] Attack basis from Autoguess:")
    print(f"S_0   = {hex(guessed_S0)}")
    print(f"S_1   = {hex(guessed_S1)}")
    print(f"S_11  = {hex(guessed_S11)}")
    print(f"S_13  = {hex(guessed_S13)}")
    print(f"R1_0  = {hex(guessed_R1_0)}")

    # Генеруємо гаму. Для розв'язання нам потрібні Z_0 та Z_1
    gamma = victim_cipher.generate_words(2)      
    Z_0 = gamma[0]
    Z_1 = gamma[1]
    print(f"\nIntercepted gamma Z_0: {hex(Z_0)}")
    print(f"Intercepted gamma Z_1: {hex(Z_1)}")

    # Алгебраїчне відновлення
    print("\n[+] Starting algebraic restoration...")
    
    # R2_1 = T(R1_0)
    R2_1 = strumok.transform_T(guessed_R1_0)
    
    # S_16 = MulAlpha(S_0) ^ MulAlphaInv(S_11) ^ S_13
    mul_a_S0 = strumok.mul_alpha(guessed_S0)
    mul_ainv_S11 = strumok.mul_alpha_inv(guessed_S11)
    S_16 = strumok.xor(strumok.xor(mul_a_S0, mul_ainv_S11), guessed_S13)
    
    # R1_1 = (Z_1 ^ S_1 ^ R2_1) - S_16
    tmp_Z1 = strumok.xor(strumok.xor(Z_1, guessed_S1), R2_1)
    R1_1 = sub64(tmp_Z1, S_16)
    
    # R2_0 = R1_1 - S_13
    calc_R2_0 = sub64(R1_1, guessed_S13)
    print(f"\n -> Restored R_2 (t=0):  {hex(calc_R2_0)}")
    
    # S_15 = (Z_0 ^ S_0 ^ R2_0) - R1_0
    tmp_Z0 = strumok.xor(strumok.xor(Z_0, guessed_S0), calc_R2_0)
    calc_S15 = sub64(tmp_Z0, guessed_R1_0)
    print(f" -> Restored S_15 (t=0): {hex(calc_S15)}")

    print("\n[+] Verification against actual victim state:")
    print(f"Actual R_2 (t=0):  {hex(actual_R2_0)}")
    print(f"Actual S_15 (t=0): {hex(actual_S15_0)}")
    
    if calc_R2_0 == actual_R2_0 and calc_S15 == actual_S15_0:
        print("\nSuccess! We algebraically restored values of R2 and S15!")
    else:
        print("\nRecovery error.")

if __name__ == "__main__":
    simulate_guess_and_determine()