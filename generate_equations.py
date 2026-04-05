def generate_strumok_autoguess_model(clocks=11):
    # Ініціалізація внутрішнього стану для t=0
    S = [f"S_{i}_t0" for i in range(16)]
    R1 = "R1_t0"
    R2 = "R2_t0"
    
    equations = []
    
    for t in range(clocks):
        Z_t = f"Z_t{t}"
        K_t = f"K_t{t}"
        
        # Формування виходу кінцевого автомата та слова гами
        equations.append(f"{Z_t} = ( {S[15]} + {R1} ) ^ {R2}")
        equations.append(f"{K_t} = {Z_t} ^ {S[0]}")
        
        # Оновлення стану FSM
        R1_next = f"R1_t{t+1}"
        R2_next = f"R2_t{t+1}"
        equations.append(f"{R1_next} = {R2} + {S[13]}")
        equations.append(f"{R2_next} = T( {R1} )") 
        
        # Оновлення стану LFSR
        S_new = f"S_15_t{t+1}"
        equations.append(f"{S_new} = MulAlpha( {S[0]} ) ^ MulAlphaInv( {S[11]} ) ^ {S[13]}")
        
        # Зсув регістрів для наступного такту
        S = S[1:] + [S_new]
        R1 = R1_next
        R2 = R2_next
        
        equations.append(f"End of clock {t}")
        
    return equations

if __name__ == "__main__":
    eqs = generate_strumok_autoguess_model(11)
    with open("strumok_autoguess.txt", "w", encoding="utf-8") as f:
        for eq in eqs:
            f.write(eq + "\n")
    print("Successfully created file 'strumok_autoguess.txt'!")