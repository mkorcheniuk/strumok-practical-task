import itertools
import time

def run_mini_autoguess():
    # Формуємо систему рівнянь
    # Змінні записуємо просто як рядки.
    equations = []
    
    for t in range(11):
        # Гама Z_t = (S_15 + R_1) ^ R_2 ^ S_0
        # Z_t перехоплена, тому додаємо її в рівняння.
        equations.append({f"Z_{t}", f"S_{15+t}", f"R1_{t}", f"R2_{t}", f"S_{t}"})
        
        # R1_next = R2 + S_13
        equations.append({f"R1_{t+1}", f"R2_{t}", f"S_{13+t}"})
        
        # R2_next = T(R1)
        equations.append({f"R2_{t+1}", f"R1_{t}"})
        
        # S_new = MulAlpha(S_0) ^ MulAlphaInv(S_11) ^ S_13
        equations.append({f"S_{16+t}", f"S_{t}", f"S_{11+t}", f"S_{13+t}"})

    # Збираємо всі унікальні змінні системи
    all_vars = set()
    for eq in equations:
        all_vars.update(eq)
        
    target_vars_count = len(all_vars)
    known_keystream = {f"Z_{t}" for t in range(11)}

    # Початковий стан, з якого ми маємо вгадати 7 змінних
    initial_state = [f"S_{i}" for i in range(16)] + ["R1_0", "R2_0"]

    print(f"General number of variables in system (11 tacts): {target_vars_count}")
    print(f"Looking for basis of 7 variables between 18 starters...")
    print("Starting brute force (31 824 combinations)...\n")
    
    start_time = time.time()
    count = 0
    
    # Перебираємо всі можливі комбінації
    for guess in itertools.combinations(initial_state, 7):
        count += 1
        
        known = known_keystream.copy()
        known.update(guess)
        
        changed = True
        while changed:
            changed = False
            for eq in equations:
                unknowns = eq - known
                
                if len(unknowns) == 1: 
                    known.add(unknowns.pop()) 
                    changed = True
                    
        if len(known) == target_vars_count:
            end_time = time.time()
            print(f"\n[Successfully found basis by {end_time - start_time:.2f} seconds!]")
            print(f"Checked combinations: {count}")
            print(f"Basis for attack (difficulty 2^448): {list(guess)}")
            return list(guess)
            
    print("Basis not found (try to add number of tacts).")

if __name__ == "__main__":
    run_mini_autoguess()