# STACK RUNNER — Register Stack Lab

No hex. Only **registers A B C D**, **digits 0–9**, and **CALL** tags (MAIN, PLOT, IRQ, SUB).

## Instructions

| Instruction | Meaning |
|-------------|---------|
| `LOAD A` | Push register A onto stack |
| `STORE B` | Pop top into register B |
| `PUSH 5` | Push digit 5 |
| `PUSH A` | Push value in register A |
| `POP C` | Pop into register C |
| `ADD` `SUB` `MUL` `DIV` | Use top two stack values |
| `CALL PLOT` | Push return marker |
| `RET` | Pop return marker |
| `PEEK` | Read top (stack unchanged) |

```bash
python stack_simulator.py
```

Type one instruction per step (or a full program on boss levels) and press **RUN**.
