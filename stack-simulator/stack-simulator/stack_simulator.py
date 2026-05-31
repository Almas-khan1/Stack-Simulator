"""
STACK RUNNER — Register Stack Game
Values: registers A,B,C,D and digits 0-9 only. No hex.
ISA: LOAD STORE PUSH POP ADD SUB MUL DIV CALL RET PEEK
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

import customtkinter as ctk

C = {
    "bg": "#0a0e1a",
    "panel": "#141a2e",
    "card": "#1c2440",
    "term": "#080c14",
    "border": "#3a4f78",
    "text": "#eef2ff",
    "dim": "#7d8ab5",
    "neon": "#3dffc8",
    "gold": "#ffc933",
    "hp": "#ff4466",
    "ok": "#3dff8a",
    "err": "#ff5566",
    "warn": "#ff9f43",
    "asm": "#6ec8ff",
    "elite": "#c084fc",
    "boss": "#ff6b6b",
    "slot": "#232d48",
    "blocks": ["#4f8fff", "#8b6cf6", "#3dffc8", "#ff6b9d", "#ff9f43", "#3dff8a"],
    "sp": "#ffd966",
}

REGS = ("A", "B", "C", "D")
CALL_TAGS = ("MAIN", "PLOT", "IRQ", "SUB")
OPS_BIN = ("ADD", "SUB", "MUL", "DIV")
OPS_ALL = ("LOAD", "STORE", "PUSH", "POP", "ADD", "SUB", "MUL", "DIV", "CALL", "RET", "PEEK")

SLOT_H = 48
SAVE = Path(__file__).with_name("stack_runner_save.json")
Mode = Literal["type", "program"]


@dataclass
class Step:
    clue: str
    answer: str


@dataclass
class Level:
    id: int
    sector: str
    name: str
    story: str
    mode: Mode
    steps: list[Step] = field(default_factory=list)
    program_answers: list[str] = field(default_factory=list)
    capacity: int = 8
    start_regs: dict = field(default_factory=dict)
    capacity_override: Optional[int] = None

    @property
    def cap(self) -> int:
        return self.capacity_override or self.capacity


LEVELS: list[Level] = [
    Level(1, "LAB 1", "Push & Pop",
          "Learn moving simple values on the stack.",
          "type",
          [Step("Put digit 5 on the stack.", "PUSH 5"),
           Step("Put digit 3 on top.", "PUSH 3"),
           Step("Remove top into register A.", "POP A")],
          start_regs={"A": 0, "B": 0, "C": 0, "D": 0}),
    Level(2, "LAB 1", "Load & Store",
          "LOAD copies a register onto the stack. STORE takes top into a register.",
          "type",
          [Step("Register B holds 4. Load it onto the stack.", "LOAD B"),
           Step("Store stack top back into register C.", "STORE C")],
          start_regs={"A": 0, "B": 4, "C": 0, "D": 0}),
    Level(3, "LAB 2", "Add",
          "ADD pops two values, adds them, pushes the result.",
          "type",
          [Step("Push digit 7.", "PUSH 7"),
           Step("Push digit 2.", "PUSH 2"),
           Step("Add the top two.", "ADD"),
           Step("Save result in register A.", "STORE A")],
          start_regs={"A": 0, "B": 0, "C": 0, "D": 0}),
    Level(4, "LAB 2", "Subtract",
          "SUB: top minus second-top (like A - B).",
          "type",
          [Step("Load register A (value 9).", "LOAD A"),
           Step("Load register B (value 4).", "LOAD B"),
           Step("Subtract.", "SUB"),
           Step("Pop result into D.", "POP D")],
          start_regs={"A": 9, "B": 4, "C": 0, "D": 0}),
    Level(5, "LAB 2", "Multiply",
          "MUL pops two values and pushes product.",
          "type",
          [Step("Push 6.", "PUSH 6"),
           Step("Push 3.", "PUSH 3"),
           Step("Multiply.", "MUL"),
           Step("Store in B.", "STORE B")],
          start_regs={"A": 0, "B": 0, "C": 0, "D": 0}),
    Level(6, "LAB 2", "Divide",
          "DIV: integer division (top ÷ second).",
          "type",
          [Step("Push 8.", "PUSH 8"),
           Step("Push 2.", "PUSH 2"),
           Step("Divide.", "DIV"),
           Step("Store in C.", "STORE C")],
          start_regs={"A": 0, "B": 0, "C": 0, "D": 0}),
    Level(7, "LAB 3", "Call & Return",
          "CALL saves where to return; RET resumes.",
          "type",
          [Step("Call subroutine PLOT.", "CALL PLOT"),
           Step("Return from PLOT.", "RET")],
          start_regs={"A": 1, "B": 2, "C": 0, "D": 0}),
    Level(8, "LAB 3", "Peek",
          "PEEK reads top without removing it.",
          "type",
          [Step("Push 4.", "PUSH 4"),
           Step("Push 1.", "PUSH 1"),
           Step("Peek (stack stays 2 high).", "PEEK")],
          start_regs={"A": 0, "B": 0, "C": 0, "D": 0}),
    Level(9, "BOSS", "Calculator",
          "Write a program: push 5, push 2, ADD, STORE A.",
          "program",
          program_answers=["PUSH 5", "PUSH 2", "ADD", "STORE A"],
          start_regs={"A": 0, "B": 0, "C": 0, "D": 0}),
    Level(10, "BOSS", "Full Recipe",
          "Program: LOAD A, LOAD B, MUL, STORE C, CALL MAIN, RET.",
          "program",
          program_answers=["LOAD A", "LOAD B", "MUL", "STORE C", "CALL MAIN", "RET"],
          start_regs={"A": 3, "B": 4, "C": 0, "D": 0},
          capacity_override=8),
]


@dataclass
class Machine:
    cap: int = 8
    stack: list = field(default_factory=list)
    regs: dict = field(default_factory=lambda: {"A": 0, "B": 0, "C": 0, "D": 0})

    def reset_regs(self, start: dict) -> None:
        for r in REGS:
            self.regs[r] = int(start.get(r, 0))

    def push_val(self, v: int) -> bool:
        if len(self.stack) >= self.cap:
            return False
        self.stack.append(v)
        return True

    def pop_val(self) -> Optional[int]:
        return self.stack.pop() if self.stack else None


def parse_token(s: str) -> tuple[str, str]:
    """Return (kind, value): reg, digit, tag."""
    s = s.upper().strip()
    if s in REGS:
        return "reg", s
    if len(s) == 1 and s.isdigit():
        return "digit", s
    if s in CALL_TAGS:
        return "tag", s
    raise ValueError(f"unknown operand: {s}")


def canon(line: str) -> str:
    line = line.upper().strip()
    if not line:
        return ""
    parts = line.split()
    op = parts[0]
    if op in OPS_BIN or op in ("RET", "PEEK"):
        return op
    if op == "CALL" and len(parts) > 1:
        tag = parts[1].upper()
        if tag not in CALL_TAGS:
            raise ValueError("CALL needs MAIN, PLOT, IRQ, or SUB")
        return f"CALL {tag}"
    if op in ("PUSH", "POP", "LOAD", "STORE") and len(parts) > 1:
        kind, val = parse_token(parts[1])
        if op == "POP" and kind != "reg":
            raise ValueError("POP needs register A-D")
        if op == "STORE" and kind != "reg":
            raise ValueError("STORE needs register A-D")
        if op == "LOAD" and kind == "reg":
            return f"LOAD {val}"
        if op == "PUSH" and kind == "digit":
            return f"PUSH {val}"
        if op == "PUSH" and kind == "reg":
            return f"PUSH {val}"
        if op == "STORE":
            return f"STORE {val}"
        if op == "POP":
            return f"POP {val}"
        raise ValueError(f"bad operand for {op}")
    raise ValueError(f"unknown opcode: {op}")


def parse_program(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = raw.split(";")[0].strip()
        if line:
            out.append(canon(line))
    return out


class StackRunnerGame(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("STACK RUNNER — Register Stack Lab")
        self.geometry("1280x860")
        self.minsize(1000, 640)
        self.configure(fg_color=C["bg"])

        self.cpu = Machine()
        self.level_i = 0
        self.step_i = 0
        self.score = 0
        self.lives = 3
        self.combo = 0
        self.high = 0
        self.stars: dict = {}
        self.peek_val: Optional[int] = None
        self._blocks: list = []
        self._inners: list = []
        self._idx_lbl: list = []
        self._rows: list = []
        self._locked = False
        self._hints = 0
        self._t0 = 0.0
        self._reg_labels: dict = {}

        self._load_save()
        self._build()
        self._load_level()
        self.after(400, self._help)

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=54)
        self.grid_columnconfigure(1, weight=46)
        self.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(self, fg_color=C["panel"], corner_radius=18, border_width=2, border_color=C["border"])
        left.grid(row=0, column=0, sticky="nsew", padx=(14, 6), pady=14)
        left.grid_rowconfigure(3, weight=1)
        left.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(left, text="STACK (bottom → top)", font=ctk.CTkFont(size=14, weight="bold"), text_color=C["neon"]).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))

        regf = ctk.CTkFrame(left, fg_color=C["term"], corner_radius=10)
        regf.grid(row=1, column=0, sticky="ew", padx=14, pady=4)
        regf.grid_columnconfigure(tuple(range(4)), weight=1)
        for i, r in enumerate(REGS):
            f = ctk.CTkFrame(regf, fg_color=C["card"], corner_radius=8)
            f.grid(row=0, column=i, padx=6, pady=8, sticky="ew")
            ctk.CTkLabel(f, text=f"REG {r}", font=ctk.CTkFont(size=10, weight="bold"), text_color=C["gold"]).pack(pady=(6, 0))
            lb = ctk.CTkLabel(f, text="0", font=ctk.CTkFont(size=22, weight="bold"), text_color=C["neon"])
            lb.pack(pady=(0, 6))
            self._reg_labels[r] = lb

        ctk.CTkLabel(left, text="PEEK →", font=ctk.CTkFont(size=10), text_color=C["dim"]).grid(row=2, column=0, sticky="w", padx=18)
        self.lbl_peek = ctk.CTkLabel(left, text="—", font=ctk.CTkFont(size=14, weight="bold"), text_color=C["warn"])
        self.lbl_peek.grid(row=2, column=0, sticky="e", padx=18)

        self.stack_area = ctk.CTkScrollableFrame(left, fg_color=C["bg"], corner_radius=12, border_width=2, border_color=C["border"])
        self.stack_area.grid(row=3, column=0, sticky="nsew", padx=14, pady=8)

        right = ctk.CTkFrame(self, fg_color=C["panel"], corner_radius=18, border_width=2, border_color=C["gold"])
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 14), pady=14)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(right, text="STACK RUNNER", font=ctk.CTkFont(size=24, weight="bold"), text_color=C["gold"]).grid(row=0, column=0, pady=(12, 0))

        hud = ctk.CTkFrame(right, fg_color=C["card"], corner_radius=10)
        hud.grid(row=0, column=0, sticky="ew", padx=12, pady=8)
        hud.grid_columnconfigure((0, 1, 2), weight=1)
        self.ui_score = self._cell(hud, 0, "SCORE")
        self.ui_lives = self._cell(hud, 1, "LIVES")
        self.ui_combo = self._cell(hud, 2, "COMBO")

        self.scroll = ctk.CTkScrollableFrame(right, fg_color="transparent", scrollbar_button_color=C["gold"])
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        g = self.scroll
        g.grid_columnconfigure(0, weight=1)

        self.ui_lvl = ctk.CTkLabel(g, text="", font=ctk.CTkFont(size=18, weight="bold"), text_color=C["asm"])
        self.ui_lvl.pack(anchor="w", padx=12, pady=4)
        self.ui_story = ctk.CTkLabel(g, text="", wraplength=350, justify="left", text_color=C["text"])
        self.ui_story.pack(anchor="w", padx=12)
        self.ui_prog = ctk.CTkProgressBar(g, progress_color=C["neon"])
        self.ui_prog.pack(fill="x", padx=12, pady=8)

        isa = ctk.CTkFrame(g, fg_color=C["term"], corner_radius=10)
        isa.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(isa, text="INSTRUCTIONS YOU CAN USE", font=ctk.CTkFont(size=10, weight="bold"), text_color=C["neon"]).pack(anchor="w", padx=10, pady=6)
        ctk.CTkLabel(
            isa,
            text="LOAD A-D   STORE A-D   PUSH digit/reg   POP A-D\nADD SUB MUL DIV   CALL MAIN|PLOT|IRQ|SUB   RET   PEEK",
            font=ctk.CTkFont(family="Consolas", size=10), justify="left", text_color=C["asm"],
        ).pack(anchor="w", padx=10, pady=(0, 8))

        obj = ctk.CTkFrame(g, fg_color=C["card"], corner_radius=12, border_width=2, border_color=C["gold"])
        obj.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(obj, text="OBJECTIVE", font=ctk.CTkFont(size=12, weight="bold"), text_color=C["gold"]).pack(anchor="w", padx=12, pady=(8, 0))
        self.ui_step = ctk.CTkLabel(obj, text="", font=ctk.CTkFont(size=10), text_color=C["dim"])
        self.ui_step.pack(anchor="w", padx=12)
        self.ui_obj = ctk.CTkLabel(obj, text="", wraplength=320, justify="left", font=ctk.CTkFont(size=14, weight="bold"))
        self.ui_obj.pack(anchor="w", padx=12, pady=(4, 10))

        self.type_panel = ctk.CTkFrame(g, fg_color=C["term"], corner_radius=12, border_width=2, border_color=C["asm"])
        self.type_panel.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(self.type_panel, text="TYPE ONE INSTRUCTION", font=ctk.CTkFont(size=11, weight="bold"), text_color=C["asm"]).pack(anchor="w", padx=12, pady=(8, 2))
        row = ctk.CTkFrame(self.type_panel, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=6)
        self.entry = ctk.CTkEntry(row, height=44, font=ctk.CTkFont(family="Consolas", size=15), placeholder_text="e.g. PUSH 5  |  LOAD A  |  ADD")
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.entry.bind("<Return>", lambda e: self._submit())
        ctk.CTkButton(row, text="RUN", width=64, height=44, fg_color=C["neon"], text_color=C["bg"], command=self._submit).pack(side="right")

        quick = ctk.CTkFrame(self.type_panel, fg_color="transparent")
        quick.pack(fill="x", padx=8, pady=(0, 8))
        ctk.CTkLabel(quick, text="Quick:", font=ctk.CTkFont(size=9), text_color=C["dim"]).pack(side="left", padx=4)
        for op in ("ADD", "SUB", "MUL", "DIV", "PEEK", "RET"):
            ctk.CTkButton(quick, text=op, width=48, height=26, font=ctk.CTkFont(size=10), fg_color=C["slot"], command=lambda o=op: self._insert(o)).pack(side="left", padx=2)
        ctk.CTkButton(self.type_panel, text="HINT (-35)", height=28, fg_color=C["card"], command=self._hint).pack(pady=(0, 8))

        self.prog_panel = ctk.CTkFrame(g, fg_color=C["term"], corner_radius=12, border_width=2, border_color=C["boss"])
        self.prog_box = ctk.CTkTextbox(self.prog_panel, height=130, font=ctk.CTkFont(family="Consolas", size=12))
        ctk.CTkLabel(self.prog_panel, text="BOSS: type full program (one line each)", font=ctk.CTkFont(size=11, weight="bold"), text_color=C["boss"]).pack(anchor="w", padx=12, pady=(10, 4))
        self.prog_box.pack(fill="x", padx=12, pady=4)
        ctk.CTkButton(self.prog_panel, text="RUN PROGRAM", height=40, fg_color=C["boss"], text_color=C["bg"], command=self._submit_prog).pack(fill="x", padx=12, pady=(0, 10))

        self.ui_fb = ctk.CTkLabel(g, text="", height=42, corner_radius=8, font=ctk.CTkFont(size=14, weight="bold"))
        self.ui_fb.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(g, text="? HELP", command=self._help).pack(pady=4)

    def _cell(self, p, col, name) -> ctk.CTkLabel:
        f = ctk.CTkFrame(p, fg_color=C["bg"], corner_radius=6)
        f.grid(row=0, column=col, padx=4, pady=6, sticky="ew")
        ctk.CTkLabel(f, text=name, font=ctk.CTkFont(size=8), text_color=C["dim"]).pack()
        lb = ctk.CTkLabel(f, text="0", font=ctk.CTkFont(size=16, weight="bold"), text_color=C["gold"])
        lb.pack()
        return lb

    def _insert(self, text: str) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def _lv(self) -> Optional[Level]:
        return LEVELS[self.level_i] if self.level_i < len(LEVELS) else None

    def _step(self) -> Optional[Step]:
        lv = self._lv()
        if not lv or lv.mode != "type" or self.step_i >= len(lv.steps):
            return None
        return lv.steps[self.step_i]

    def _load_level(self) -> None:
        lv = self._lv()
        if not lv:
            self._win()
            return
        self.cpu = Machine(lv.cap)
        self.cpu.reset_regs(lv.start_regs)
        self.cpu.stack.clear()
        self.peek_val = None
        self.step_i = 0
        self._hints = 0
        self._t0 = time.time()
        self._locked = False
        self._rebuild_stack()

        self.ui_lvl.configure(text=f"{lv.sector} — LVL {lv.id}: {lv.name}")
        self.ui_story.configure(text=lv.story)
        self.type_panel.pack_forget()
        self.prog_panel.pack_forget()
        if lv.mode == "program":
            self.prog_panel.pack(fill="x", padx=12, pady=4)
            self.prog_box.delete("1.0", "end")
            self.ui_step.configure(text="Write every line, then RUN PROGRAM")
            self.ui_obj.configure(text=lv.story)
            self.ui_prog.set(0)
        else:
            self.type_panel.pack(fill="x", padx=12, pady=4)
            self._show_step()
        self.ui_fb.configure(text="", fg_color=C["card"])
        self._refresh_hud()

    def _show_step(self) -> None:
        lv, st = self._lv(), self._step()
        if not lv or not st:
            return
        self.ui_step.configure(text=f"Step {self.step_i + 1} / {len(lv.steps)}")
        self.ui_obj.configure(text=st.clue)
        self.ui_prog.set(self.step_i / max(1, len(lv.steps)))
        self.entry.delete(0, "end")
        self.entry.focus()

    def _submit(self) -> None:
        if self._locked:
            return
        st = self._step()
        if not st:
            return
        raw = self.entry.get().strip()
        if not raw:
            return
        try:
            got = canon(raw)
            want = canon(st.answer)
        except ValueError as e:
            self._bad(str(e))
            return
        if got != want:
            self._bad("Wrong instruction for this objective.")
            return
        if not self._run(got):
            return
        pts = 100 + self.combo * 30
        self.combo += 1
        self.score += pts
        self._good(f"{got}  (+{pts})")
        self.step_i += 1
        lv = self._lv()
        if lv and self.step_i >= len(lv.steps):
            self.after(700, self._done_level)
        else:
            self.after(400, self._show_step)
        self._refresh_hud()

    def _submit_prog(self) -> None:
        if self._locked:
            return
        lv = self._lv()
        if not lv:
            return
        try:
            lines = parse_program(self.prog_box.get("1.0", "end"))
            want = [canon(x) for x in lv.program_answers]
        except ValueError as e:
            self._bad(str(e))
            return
        if lines != want:
            self._bad("Program does not match required steps.")
            return
        snap = list(self.cpu.stack)
        regs = dict(self.cpu.regs)
        for ln in lines:
            if not self._run(ln):
                self.cpu.stack = snap
                self.cpu.regs = regs
                self._paint()
                return
        self.score += 400
        self._good("PROGRAM SUCCESS +400")
        self.after(900, self._done_level)

    def _run(self, asm: str) -> bool:
        op = asm.split()[0]
        if op == "PUSH":
            arg = asm.split()[1]
            kind, val = parse_token(arg)
            v = self.cpu.regs[val] if kind == "reg" else int(val)
            if not self.cpu.push_val(v):
                self._bad("Stack overflow!")
                return False
        elif op == "LOAD":
            r = asm.split()[1]
            if not self.cpu.push_val(self.cpu.regs[r]):
                self._bad("Stack overflow!")
                return False
        elif op == "STORE":
            r = asm.split()[1]
            v = self.cpu.pop_val()
            if v is None:
                self._bad("Stack underflow!")
                return False
            self.cpu.regs[r] = v
        elif op == "POP":
            r = asm.split()[1]
            v = self.cpu.pop_val()
            if v is None:
                self._bad("Stack underflow!")
                return False
            self.cpu.regs[r] = v
        elif op in OPS_BIN:
            b = self.cpu.pop_val()
            a = self.cpu.pop_val()
            if a is None or b is None:
                self._bad("Need 2 values on stack!")
                return False
            if op == "ADD":
                r = a + b
            elif op == "SUB":
                r = a - b  # a below, b on top → a - b
            elif op == "MUL":
                r = a * b
            else:
                if b == 0:
                    self._bad("Divide by zero!")
                    return False
                r = a // b
            if not self.cpu.push_val(r):
                self._bad("Stack overflow!")
                return False
        elif op == "CALL":
            tag = asm.split()[1]
            if not self.cpu.push_val(f"@{tag}"):
                self._bad("Overflow on CALL!")
                return False
        elif op == "RET":
            v = self.cpu.pop_val()
            if v is None:
                self._bad("RET with empty stack!")
                return False
        elif op == "PEEK":
            if not self.cpu.stack:
                self._bad("Empty stack!")
                return False
            self.peek_val = self.cpu.stack[-1]
        self._paint()
        return True

    def _hint(self) -> None:
        st = self._step()
        if not st:
            return
        self._hints += 1
        self.score = max(0, self.score - 35)
        op = st.answer.split()[0]
        self.ui_fb.configure(text=f"Hint: starts with {op}", fg_color=C["warn"], text_color=C["bg"])
        self._refresh_hud()

    def _done_level(self) -> None:
        self.score += 200
        self.level_i += 1
        self.combo = 0
        self._save()
        self._good("LEVEL COMPLETE +200")
        self.after(1000, self._load_level)

    def _bad(self, msg: str) -> None:
        self.combo = 0
        self.lives -= 1
        self.ui_fb.configure(text=f"✗ {msg}", fg_color=C["err"], text_color=C["bg"])
        self._shake()
        self._refresh_hud()
        if self.lives <= 0:
            self.after(600, self._over)
        else:
            self._locked = False

    def _good(self, msg: str) -> None:
        self.ui_fb.configure(text=f"✓ {msg}", fg_color=C["ok"], text_color=C["bg"])
        if self.score > self.high:
            self.high = self.score

    def _over(self) -> None:
        self.lives, self.level_i, self.score = 3, 0, 0
        self._save()
        self._load_level()

    def _win(self) -> None:
        self.ui_obj.configure(text="All levels done! You mastered the register stack.")
        self.type_panel.pack_forget()
        self.prog_panel.pack_forget()

    def _rebuild_stack(self) -> None:
        for r in self._rows:
            if r:
                r.destroy()
        self._rows, self._inners, self._idx_lbl, self._blocks = [], [], [], []
        cap = self.cpu.cap
        self._inners = [None] * cap
        self._idx_lbl = [None] * cap
        self._rows = [None] * cap
        for i in range(cap - 1, -1, -1):
            row = ctk.CTkFrame(self.stack_area, height=SLOT_H + 6, fg_color="transparent")
            row.pack(fill="x", pady=2)
            row.pack_propagate(False)
            row.grid_columnconfigure(1, weight=1)
            lb = ctk.CTkLabel(row, text=f"{i}", font=ctk.CTkFont(size=10), width=28, text_color=C["dim"])
            lb.grid(row=0, column=0)
            slot = ctk.CTkFrame(row, fg_color=C["slot"], corner_radius=6, height=SLOT_H)
            slot.grid(row=0, column=1, sticky="ew", padx=(0, 6))
            slot.grid_propagate(False)
            inner = ctk.CTkFrame(slot, fg_color="transparent")
            inner.grid(row=0, column=0, sticky="nsew", padx=3, pady=3)
            inner.grid_columnconfigure(0, weight=1)
            self._rows[i] = row
            self._inners[i] = inner
            self._idx_lbl[i] = lb
        self._paint()

    def _paint(self) -> None:
        for b in self._blocks:
            b.destroy()
        self._blocks.clear()
        for i, v in enumerate(self.cpu.stack):
            inner = self._inners[i]
            blk = ctk.CTkFrame(inner, fg_color=C["blocks"][i % len(C["blocks"])], corner_radius=5)
            blk.grid(row=0, column=0, sticky="nsew")
            txt = str(v) if not isinstance(v, int) else str(v)
            ctk.CTkLabel(blk, text=txt, font=ctk.CTkFont(size=15, weight="bold")).grid(row=0)
            if i == len(self.cpu.stack) - 1:
                blk.configure(border_width=2, border_color=C["sp"])
            self._blocks.append(blk)
        n = len(self.cpu.stack)
        for i, lb in enumerate(self._idx_lbl):
            if lb:
                lb.configure(text=f"{i}", text_color=C["dim"])
        if n:
            self._idx_lbl[n - 1].configure(text=f"▶{n-1}", text_color=C["sp"])
        for r in REGS:
            self._reg_labels[r].configure(text=str(self.cpu.regs[r]))
        self.lbl_peek.configure(text=str(self.peek_val) if self.peek_val is not None else "—")

    def _refresh_hud(self) -> None:
        self.ui_score.configure(text=str(self.score))
        self.ui_lives.configure(text="♥" * self.lives + "♡" * (3 - self.lives))
        self.ui_combo.configure(text=f"×{1 + self.combo * 0.2:.1f}")

    def _shake(self) -> None:
        bc = self.stack_area.cget("border_color")
        for i, c in enumerate([C["err"], bc]):
            self.after(i * 60, lambda col=c: self.stack_area.configure(border_color=col))

    def _help(self) -> None:
        w = ctk.CTkToplevel(self)
        w.title("Help")
        w.geometry("500x420")
        w.transient(self)
        w.grab_set()
        t = (
            "VALUES: digits 0-9, registers A B C D, CALL tags MAIN PLOT IRQ SUB\n\n"
            "LOAD A   → push register A onto stack\n"
            "STORE B  → pop top into register B\n"
            "PUSH 5   → push digit 5\n"
            "PUSH A   → push value held in A\n"
            "POP C    → pop into register C\n"
            "ADD SUB MUL DIV → work on top two numbers\n"
            "CALL PLOT → push return marker\n"
            "RET      → pop return marker\n"
            "PEEK     → see top (stack unchanged)\n\n"
            "Type the full instruction and press RUN."
        )
        ctk.CTkLabel(w, text=t, justify="left", wraplength=460).pack(padx=20, pady=20)
        ctk.CTkButton(w, text="OK", command=w.destroy).pack(pady=10)

    def _load_save(self) -> None:
        try:
            if SAVE.exists():
                d = json.loads(SAVE.read_text())
                self.high = d.get("high", 0)
                self.level_i = min(d.get("level", 0), len(LEVELS) - 1)
        except Exception:
            pass

    def _save(self) -> None:
        try:
            SAVE.write_text(json.dumps({"high": self.high, "level": self.level_i}))
        except Exception:
            pass


def main() -> None:
    StackRunnerGame().mainloop()


if __name__ == "__main__":
    main()
