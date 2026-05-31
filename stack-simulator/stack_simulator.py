
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional

try:
    import customtkinter as ctk
except ModuleNotFoundError:
    import ctk_compat as ctk


REGS = ("A", "B", "C", "D")
CALL_TAGS = ("MAIN", "PLOT", "IRQ", "SUB")
OPS_BIN = ("ADD", "SUB", "MUL", "DIV")
OPS_ZERO = ("ADD", "SUB", "MUL", "DIV", "RET", "PEEK", "ISEMPTY", "ISFULL")
OPS_ALL = (
    "LOAD",
    "STORE",
    "PUSH",
    "POP",
    "ADD",
    "SUB",
    "MUL",
    "DIV",
    "CALL",
    "RET",
    "PEEK",
    "ISEMPTY",
    "ISFULL",
)


C = {
    "bg": "#f7f5ef",
    "surface": "#fffdf8",
    "panel": "#ffffff",
    "panel2": "#f0f7ff",
    "ink": "#172033",
    "muted": "#667085",
    "soft": "#e7edf6",
    "line": "#cbd5e1",
    "blue": "#2563eb",
    "cyan": "#0891b2",
    "green": "#16a34a",
    "lime": "#65a30d",
    "amber": "#d97706",
    "orange": "#ea580c",
    "red": "#dc2626",
    "pink": "#db2777",
    "violet": "#7c3aed",
    "slot": "#eaf2ff",
    "slot_alt": "#fff7ed",
    "sp": "#f59e0b",
    "blocks": ["#60a5fa", "#34d399", "#fbbf24", "#fb7185", "#a78bfa", "#22d3ee"],
}


@dataclass
class Machine:
    cap: int = 8
    stack: list[Any] = field(default_factory=list)
    regs: dict[str, int] = field(default_factory=lambda: {"A": 0, "B": 0, "C": 0, "D": 0})
    flags: dict[str, bool] = field(default_factory=lambda: {"EMPTY": True, "FULL": False, "ZERO": False, "ERROR": False})
    last_peek: Optional[Any] = None

    def reset(self) -> None:
        self.stack.clear()
        self.regs.update({"A": 0, "B": 0, "C": 0, "D": 0})
        self.flags.update({"EMPTY": True, "FULL": False, "ZERO": False, "ERROR": False})
        self.last_peek = None

    def snapshot(self) -> dict[str, Any]:
        return {
            "stack": list(self.stack),
            "regs": dict(self.regs),
            "flags": dict(self.flags),
            "peek": self.last_peek,
        }

    def refresh_flags(self) -> None:
        self.flags["EMPTY"] = len(self.stack) == 0
        self.flags["FULL"] = len(self.stack) >= self.cap


@dataclass
class ExecutionResult:
    ok: bool
    title: str
    message: str
    micro_ops: list[str]
    before: dict[str, Any]
    after: dict[str, Any]


@dataclass
class Demo:
    name: str
    purpose: str
    lines: list[str]


DEMOS = [
    Demo("Addition", "Push two numbers, add them, store the answer in A.", ["PUSH 5", "PUSH 2", "ADD", "STORE A"]),
    Demo("Register Multiply", "Load A and B, multiply, store result in C.", ["LOAD A", "LOAD B", "MUL", "STORE C"]),
    Demo("Stack Checks", "See ISEMPTY and ISFULL flags update as the stack changes.", ["ISEMPTY", "PUSH 1", "PUSH 2", "PEEK", "ISFULL"]),
    Demo("Call Frame", "CALL pushes a return marker. RET removes it.", ["CALL SUB", "RET"]),
]


def parse_operand(text: str) -> tuple[str, Any]:
    token = text.strip().upper()
    if token in REGS:
        return "reg", token
    if token in CALL_TAGS:
        return "tag", token
    if token.lstrip("-").isdigit():
        return "int", int(token)
    raise ValueError(f"Unknown operand '{text}'. Use A-D, a decimal number, or MAIN/PLOT/IRQ/SUB.")


def canon(line: str) -> str:
    clean = line.split(";")[0].strip().upper()
    if not clean:
        return ""
    parts = clean.replace(",", " ").split()
    op = parts[0]
    if op not in OPS_ALL:
        raise ValueError(f"Unknown opcode '{op}'.")

    if op in OPS_ZERO:
        if len(parts) != 1:
            raise ValueError(f"{op} does not take an operand.")
        return op

    if len(parts) != 2:
        raise ValueError(f"{op} needs exactly one operand.")

    kind, value = parse_operand(parts[1])
    if op in ("LOAD", "STORE", "POP") and kind != "reg":
        raise ValueError(f"{op} needs a register operand: A, B, C, or D.")
    if op == "CALL" and kind != "tag":
        raise ValueError("CALL needs MAIN, PLOT, IRQ, or SUB.")
    if op == "PUSH" and kind not in ("reg", "int"):
        raise ValueError("PUSH needs a register A-D or a decimal number.")
    return f"{op} {value}"


def parse_program(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.splitlines():
        clean = canon(raw)
        if clean:
            lines.append(clean)
    return lines


class StackRunnerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.title("Stack Runner - Register Stack Simulator")
        self.geometry("1360x840")
        self.minsize(1120, 700)
        self.configure(fg_color=C["bg"])

        self.cpu = Machine(cap=8)
        self.cpu.regs.update({"A": 0, "B": 0, "C": 0, "D": 0})
        self.program: list[str] = []
        self.pc = 0
        self.history: list[str] = []
        self.slot_frames: list[ctk.CTkFrame] = []
        self.slot_labels: list[ctk.CTkLabel] = []
        self.slot_index: list[ctk.CTkLabel] = []
        self.reg_labels: dict[str, ctk.CTkLabel] = {}
        self.flag_labels: dict[str, ctk.CTkLabel] = {}

        self._build()
        self._paint()
        self._explain_idle()

    def _build(self) -> None:
        self._build_header()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.body = ctk.CTkScrollableFrame(self, fg_color=C["bg"], corner_radius=0)
        self.body.grid(row=1, column=0, sticky="nsew")
        self.content = getattr(self.body, "content", self.body)
        self.content.grid_columnconfigure(0, weight=34, uniform="main")
        self.content.grid_columnconfigure(1, weight=42, uniform="main")
        self.content.grid_columnconfigure(2, weight=32, uniform="main")
        self.content.grid_rowconfigure(0, weight=1)

        self._build_left()
        self._build_center()
        self._build_right()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color=C["surface"], corner_radius=0, border_width=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        title = ctk.CTkLabel(
            header,
            text="STACK RUNNER",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=C["ink"],
        )
        title.grid(row=0, column=0, padx=(20, 12), pady=14, sticky="w")
        subtitle = ctk.CTkLabel(
            header,
            text="Assembly stack simulator for PUSH, POP, PEEK, ISEMPTY, ISFULL, LOAD/STORE and arithmetic instructions",
            font=ctk.CTkFont(size=13),
            text_color=C["muted"],
        )
        subtitle.grid(row=0, column=1, sticky="w")

        self.status = ctk.CTkLabel(
            header,
            text="READY",
            width=110,
            fg_color=C["green"],
            corner_radius=16,
            text_color="white",
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.status.grid(row=0, column=2, padx=20, sticky="e")

    def _panel(self, parent: Any, title: str, color: str = C["panel"]) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=color, corner_radius=14, border_width=1, border_color=C["line"])
        ctk.CTkLabel(frame, text=title, font=ctk.CTkFont(size=14, weight="bold"), text_color=C["ink"]).pack(
            anchor="w", padx=14, pady=(12, 5)
        )
        return frame

    def _build_left(self) -> None:
        left = ctk.CTkFrame(self.content, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(16, 8), pady=(14, 16))
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)

        reg_panel = self._panel(left, "CPU Registers")
        reg_panel.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        reg_grid = ctk.CTkFrame(reg_panel, fg_color="transparent")
        reg_grid.pack(fill="x", padx=10, pady=(0, 12))
        reg_grid.grid_columnconfigure((0, 1), weight=1)
        for i, reg in enumerate(REGS):
            card = ctk.CTkFrame(reg_grid, fg_color=C["panel2"], corner_radius=10, border_width=1, border_color=C["soft"])
            card.grid(row=i // 2, column=i % 2, padx=5, pady=5, sticky="ew")
            ctk.CTkLabel(card, text=f"Register {reg}", text_color=C["muted"], font=ctk.CTkFont(size=11)).pack(
                anchor="w", padx=10, pady=(7, 0)
            )
            value = ctk.CTkLabel(card, text="0", text_color=C["blue"], font=ctk.CTkFont(size=25, weight="bold"))
            value.pack(anchor="w", padx=10, pady=(0, 7))
            self.reg_labels[reg] = value

        stack_panel = self._panel(left, "Stack Memory")
        stack_panel.grid(row=1, column=0, sticky="nsew")
        stack_panel.grid_rowconfigure(1, weight=1)
        stack_panel.grid_columnconfigure(0, weight=1)
        self.stack_meta = ctk.CTkLabel(stack_panel, text="", text_color=C["muted"], font=ctk.CTkFont(size=12))
        self.stack_meta.pack(anchor="w", padx=14, pady=(0, 6))
        self.stack_area = ctk.CTkFrame(stack_panel, fg_color=C["surface"], corner_radius=12, border_width=1, border_color=C["line"])
        self.stack_area.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self._build_slots()

    def _build_center(self) -> None:
        center = ctk.CTkFrame(self.content, fg_color="transparent")
        center.grid(row=0, column=1, sticky="nsew", padx=8, pady=(14, 16))
        center.grid_rowconfigure(2, weight=1)
        center.grid_columnconfigure(0, weight=1)

        entry_panel = self._panel(center, "Instruction Console", C["surface"])
        entry_panel.grid(row=0, column=0, sticky="ew")

        row = ctk.CTkFrame(entry_panel, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 10))
        self.instruction = ctk.CTkEntry(
            row,
            height=46,
            font=ctk.CTkFont(family="Consolas", size=16),
            placeholder_text="Type instruction, e.g. PUSH 5, LOAD A, ADD, ISEMPTY",
            border_color=C["blue"],
        )
        self.instruction.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.instruction.bind("<Return>", lambda _event: self.run_one())
        ctk.CTkButton(row, text="Run Step", height=46, fg_color=C["blue"], command=self.run_one).pack(side="left")

        quick = ctk.CTkFrame(entry_panel, fg_color="transparent")
        quick.pack(fill="x", padx=10, pady=(0, 12))
        for op, color in [
            ("PUSH 5", C["blue"]),
            ("POP A", C["cyan"]),
            ("PEEK", C["amber"]),
            ("ADD", C["green"]),
            ("SUB", C["orange"]),
            ("MUL", C["violet"]),
            ("DIV", C["pink"]),
            ("ISEMPTY", C["lime"]),
            ("ISFULL", C["red"]),
        ]:
            ctk.CTkButton(
                quick,
                text=op,
                height=28,
                width=72,
                fg_color=color,
                command=lambda text=op: self._fill_instruction(text),
            ).pack(side="left", padx=3, pady=2)

        program_panel = self._panel(center, "Mini Program Runner", C["panel"])
        program_panel.grid(row=1, column=0, sticky="ew", pady=10)
        self.program_box = ctk.CTkTextbox(program_panel, height=126, font=ctk.CTkFont(family="Consolas", size=13))
        self.program_box.pack(fill="x", padx=12, pady=(0, 10))
        self.program_box.insert("1.0", "PUSH 5\nPUSH 2\nADD\nSTORE A")

        controls = ctk.CTkFrame(program_panel, fg_color="transparent")
        controls.pack(fill="x", padx=12, pady=(0, 12))
        ctk.CTkButton(controls, text="Load Program", fg_color=C["cyan"], command=self.load_program).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(controls, text="Step Program", fg_color=C["blue"], command=self.step_program).pack(
            side="left", padx=6
        )
        ctk.CTkButton(controls, text="Run All", fg_color=C["green"], command=self.run_program).pack(side="left", padx=6)
        ctk.CTkButton(controls, text="Reset CPU", fg_color=C["red"], command=self.reset_cpu).pack(side="right")

        trace_panel = self._panel(center, "What Happened Behind the Instruction", C["surface"])
        trace_panel.grid(row=2, column=0, sticky="nsew")
        trace_panel.grid_rowconfigure(1, weight=1)
        trace_panel.grid_columnconfigure(0, weight=1)
        self.trace_title = ctk.CTkLabel(
            trace_panel,
            text="",
            text_color=C["blue"],
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self.trace_title.pack(anchor="w", padx=14, pady=(0, 4))
        self.trace = ctk.CTkTextbox(
            trace_panel,
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color="#fbfdff",
            text_color=C["ink"],
            border_width=1,
            border_color=C["soft"],
        )
        self.trace.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.trace.configure(state="disabled")

    def _build_right(self) -> None:
        right = ctk.CTkFrame(self.content, fg_color="transparent")
        right.grid(row=0, column=2, sticky="nsew", padx=(8, 16), pady=(14, 16))
        right.grid_rowconfigure(3, weight=1)
        right.grid_columnconfigure(0, weight=1)

        flags = self._panel(right, "Flags and Stack Checks", C["surface"])
        flags.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        grid = ctk.CTkFrame(flags, fg_color="transparent")
        grid.pack(fill="x", padx=10, pady=(0, 12))
        grid.grid_columnconfigure((0, 1), weight=1)
        for i, name in enumerate(("EMPTY", "FULL", "ZERO", "ERROR")):
            pill = ctk.CTkLabel(
                grid,
                text=f"{name}: 0",
                height=34,
                corner_radius=17,
                fg_color=C["soft"],
                text_color=C["ink"],
                font=ctk.CTkFont(size=12, weight="bold"),
            )
            pill.grid(row=i // 2, column=i % 2, sticky="ew", padx=5, pady=5)
            self.flag_labels[name] = pill

        isa = self._panel(right, "Instruction Set Reference", C["panel"])
        isa.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        text = (
            "PUSH x     push digit/register value\n"
            "POP R      remove top into register\n"
            "PEEK       read top without removing\n"
            "ISEMPTY    set EMPTY flag\n"
            "ISFULL     set FULL flag\n"
            "LOAD R     push register value\n"
            "STORE R    pop top into register\n"
            "ADD        pop a,b -> push a+b\n"
            "SUB        pop a,b -> push a-b\n"
            "MUL        pop a,b -> push a*b\n"
            "DIV        pop a,b -> push a//b\n"
            "CALL tag   push return marker\n"
            "RET        pop return marker"
        )
        ctk.CTkLabel(
            isa,
            text=text,
            justify="left",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color=C["ink"],
        ).pack(anchor="w", padx=14, pady=(0, 12))

        demos = self._panel(right, "Classroom Examples", C["surface"])
        demos.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        for demo in DEMOS:
            btn = ctk.CTkButton(
                demos,
                text=demo.name,
                anchor="w",
                height=34,
                fg_color=C["panel2"],
                hover_color=C["soft"],
                text_color=C["ink"],
                command=lambda d=demo: self.load_demo(d),
            )
            btn.pack(fill="x", padx=12, pady=3)
        self.demo_note = ctk.CTkLabel(demos, text="", text_color=C["muted"], wraplength=310, justify="left")
        self.demo_note.pack(anchor="w", padx=14, pady=(4, 12))

        hist = self._panel(right, "Execution Log", C["panel"])
        hist.grid(row=3, column=0, sticky="nsew")
        hist.grid_rowconfigure(1, weight=1)
        hist.grid_columnconfigure(0, weight=1)
        self.log = ctk.CTkTextbox(hist, font=ctk.CTkFont(family="Consolas", size=12), fg_color="#fffaf0")
        self.log.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.log.configure(state="disabled")

    def _build_slots(self) -> None:
        for widget in self.stack_area.winfo_children():
            widget.destroy()
        self.slot_frames.clear()
        self.slot_labels.clear()
        self.slot_index.clear()
        for visible_row, i in enumerate(range(self.cpu.cap - 1, -1, -1)):
            self.stack_area.grid_rowconfigure(visible_row, weight=1)
            self.stack_area.grid_columnconfigure(1, weight=1)
            idx = ctk.CTkLabel(
                self.stack_area,
                text=f"{i}",
                width=42,
                font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
                text_color=C["muted"],
            )
            idx.grid(row=visible_row, column=0, sticky="ns", padx=(8, 3), pady=4)
            slot = ctk.CTkFrame(
                self.stack_area,
                height=54,
                fg_color=C["slot"] if i % 2 == 0 else C["slot_alt"],
                corner_radius=9,
                border_width=1,
                border_color=C["soft"],
            )
            slot.grid(row=visible_row, column=1, sticky="nsew", padx=(0, 10), pady=4)
            slot.grid_propagate(False)
            label = ctk.CTkLabel(slot, text="", text_color=C["ink"], font=ctk.CTkFont(size=17, weight="bold"))
            label.place(relx=0.5, rely=0.5, anchor="center")
            self.slot_frames.insert(0, slot)
            self.slot_labels.insert(0, label)
            self.slot_index.insert(0, idx)

    def _fill_instruction(self, text: str) -> None:
        self.instruction.delete(0, "end")
        self.instruction.insert(0, text)
        self.instruction.focus()

    def reset_cpu(self) -> None:
        self.cpu.reset()
        self.cpu.regs.update({"A": 3, "B": 4, "C": 0, "D": 0})
        self.program.clear()
        self.pc = 0
        self.history.clear()
        self._paint()
        self._write_log("")
        self._explain_idle()
        self._set_status("RESET", C["amber"])

    def load_demo(self, demo: Demo) -> None:
        self.program_box.delete("1.0", "end")
        self.program_box.insert("1.0", "\n".join(demo.lines))
        self.demo_note.configure(text=demo.purpose)
        self.load_program()

    def load_program(self) -> None:
        try:
            self.program = parse_program(self.program_box.get("1.0", "end"))
        except ValueError as exc:
            self._show_error(str(exc))
            return
        self.pc = 0
        self._set_status(f"PROGRAM LOADED ({len(self.program)} lines)", C["cyan"])
        self._write_trace("Program loaded", [f"PC starts at 0.", f"Ready to run {len(self.program)} instruction(s)."])
        self._append_log(f"Loaded program with {len(self.program)} instruction(s).")

    def step_program(self) -> None:
        if not self.program:
            self.load_program()
        if self.pc >= len(self.program):
            self._set_status("PROGRAM DONE", C["green"])
            self._write_trace("Program complete", ["There are no more program instructions to execute."])
            return
        asm = self.program[self.pc]
        self.pc += 1
        self.execute(asm, source=f"PC={self.pc - 1}")

    def run_program(self) -> None:
        if not self.program:
            self.load_program()
        while self.pc < len(self.program):
            before_pc = self.pc
            self.step_program()
            if self.cpu.flags["ERROR"] or self.pc == before_pc:
                break

    def run_one(self) -> None:
        raw = self.instruction.get().strip()
        if not raw:
            return
        try:
            asm = canon(raw)
        except ValueError as exc:
            self._show_error(str(exc))
            return
        self.execute(asm, source="console")
        self.instruction.select_range(0, "end")

    def execute(self, asm: str, source: str = "console") -> None:
        try:
            result = self._execute(asm)
        except ValueError as exc:
            self._show_error(str(exc))
            return
        self._paint()
        self._show_result(result)
        self._append_log(f"{time.strftime('%H:%M:%S')}  {source:<8} {asm:<12} {result.message}")
        self._set_status("OK" if result.ok else "ERROR", C["green"] if result.ok else C["red"])

    def _execute(self, asm: str) -> ExecutionResult:
        asm = canon(asm)
        before = self.cpu.snapshot()
        self.cpu.flags["ERROR"] = False
        op = asm.split()[0]
        micro: list[str] = [f"Decode instruction: opcode={op}."]

        def fail(message: str) -> ExecutionResult:
            self.cpu.flags["ERROR"] = True
            self.cpu.refresh_flags()
            return ExecutionResult(False, f"{op} blocked", message, micro + [f"Stop: {message}"], before, self.cpu.snapshot())

        if op == "PUSH":
            operand = asm.split()[1]
            kind, value = parse_operand(operand)
            data = self.cpu.regs[value] if kind == "reg" else value
            micro.append(f"Resolve operand {operand}: value={data}.")
            if len(self.cpu.stack) >= self.cpu.cap:
                return fail("Stack overflow. ISFULL is true.")
            self.cpu.stack.append(data)
            micro.append(f"Write {data} into stack[{len(self.cpu.stack) - 1}].")
            micro.append("Move stack pointer one slot upward.")
            msg = f"Pushed {data}."

        elif op == "LOAD":
            reg = asm.split()[1]
            if len(self.cpu.stack) >= self.cpu.cap:
                return fail("Stack overflow. Register value cannot be loaded.")
            data = self.cpu.regs[reg]
            self.cpu.stack.append(data)
            micro.append(f"Read register {reg}={data}.")
            micro.append(f"Copy {data} into stack[{len(self.cpu.stack) - 1}]. Register {reg} stays unchanged.")
            msg = f"Loaded {reg} onto the stack."

        elif op in ("STORE", "POP"):
            reg = asm.split()[1]
            if not self.cpu.stack:
                return fail("Stack underflow. There is no top value to remove.")
            data = self.cpu.stack.pop()
            if not isinstance(data, int):
                return fail(f"Top value {data} is a return marker, not a number for register {reg}.")
            self.cpu.regs[reg] = data
            micro.append(f"Read top value {data}.")
            micro.append(f"Remove stack[{len(self.cpu.stack)}].")
            micro.append(f"Write {data} into register {reg}.")
            msg = f"{op} placed {data} into {reg}."

        elif op in OPS_BIN:
            if len(self.cpu.stack) < 2:
                return fail(f"{op} needs two numeric values on the stack.")
            b = self.cpu.stack.pop()
            a = self.cpu.stack.pop()
            if not isinstance(a, int) or not isinstance(b, int):
                return fail(f"{op} can only operate on numeric stack values.")
            micro.append(f"Pop second operand b={b} from the top.")
            micro.append(f"Pop first operand a={a} from the next slot.")
            if op == "ADD":
                value = a + b
                formula = f"{a} + {b}"
            elif op == "SUB":
                value = a - b
                formula = f"{a} - {b}"
            elif op == "MUL":
                value = a * b
                formula = f"{a} * {b}"
            else:
                if b == 0:
                    self.cpu.stack.extend([a, b])
                    return fail("Division by zero is not allowed.")
                value = a // b
                formula = f"{a} // {b}"
            self.cpu.stack.append(value)
            self.cpu.flags["ZERO"] = value == 0
            micro.append(f"ALU computes {formula} = {value}.")
            micro.append(f"Push result {value} back onto the stack.")
            msg = f"{op} result is {value}."

        elif op == "CALL":
            tag = asm.split()[1]
            if len(self.cpu.stack) >= self.cpu.cap:
                return fail("Stack overflow. Cannot save return address.")
            marker = f"RET:{tag}"
            self.cpu.stack.append(marker)
            micro.append(f"Create return marker {marker}.")
            micro.append("Push return marker so RET can resume later.")
            msg = f"CALL saved return marker for {tag}."

        elif op == "RET":
            if not self.cpu.stack:
                return fail("RET needs a return marker on the stack.")
            marker = self.cpu.stack.pop()
            micro.append(f"Pop top item {marker}.")
            if not isinstance(marker, str) or not marker.startswith("RET:"):
                return fail(f"{marker} is not a valid return marker.")
            micro.append(f"Control returns from {marker[4:]}.")
            msg = f"Returned from {marker[4:]}."

        elif op == "PEEK":
            if not self.cpu.stack:
                return fail("PEEK cannot read an empty stack.")
            self.cpu.last_peek = self.cpu.stack[-1]
            micro.append(f"Read stack[{len(self.cpu.stack) - 1}] = {self.cpu.last_peek}.")
            micro.append("No pop occurs. Stack pointer does not move.")
            msg = f"Peek saw {self.cpu.last_peek}."

        elif op == "ISEMPTY":
            self.cpu.flags["EMPTY"] = len(self.cpu.stack) == 0
            micro.append(f"Compare SP with 0. EMPTY={self.cpu.flags['EMPTY']}.")
            msg = f"EMPTY flag is {int(self.cpu.flags['EMPTY'])}."

        elif op == "ISFULL":
            self.cpu.flags["FULL"] = len(self.cpu.stack) >= self.cpu.cap
            micro.append(f"Compare SP with capacity {self.cpu.cap}. FULL={self.cpu.flags['FULL']}.")
            msg = f"FULL flag is {int(self.cpu.flags['FULL'])}."

        else:
            return fail("Instruction not implemented.")

        self.cpu.refresh_flags()
        after = self.cpu.snapshot()
        return ExecutionResult(True, f"{op} executed", msg, micro, before, after)

    def _paint(self) -> None:
        self.cpu.refresh_flags()
        top = len(self.cpu.stack) - 1
        self.stack_meta.configure(text=f"Capacity: {self.cpu.cap}    Size: {len(self.cpu.stack)}    SP: {top if top >= 0 else 'NULL'}")

        for i in range(self.cpu.cap):
            value = self.cpu.stack[i] if i < len(self.cpu.stack) else ""
            is_top = i == top
            self.slot_labels[i].configure(text=str(value))
            self.slot_frames[i].configure(
                fg_color=C["blocks"][i % len(C["blocks"])] if value != "" else (C["slot"] if i % 2 == 0 else C["slot_alt"]),
                border_color=C["sp"] if is_top else C["soft"],
                border_width=3 if is_top else 1,
            )
            self.slot_index[i].configure(text=f"SP -> {i}" if is_top else f"{i}", text_color=C["sp"] if is_top else C["muted"])

        for reg in REGS:
            self.reg_labels[reg].configure(text=str(self.cpu.regs[reg]))

        for name, label in self.flag_labels.items():
            on = bool(self.cpu.flags[name])
            label.configure(
                text=f"{name}: {int(on)}",
                fg_color=C["green"] if on and name != "ERROR" else C["red"] if on else C["soft"],
                text_color="white" if on else C["ink"],
            )

    def _show_result(self, result: ExecutionResult) -> None:
        before_stack = result.before["stack"]
        after_stack = result.after["stack"]
        before_regs = result.before["regs"]
        after_regs = result.after["regs"]
        lines = [
            result.message,
            "",
            "MICRO-OPERATIONS",
            *[f"  {i + 1}. {line}" for i, line in enumerate(result.micro_ops)],
            "",
            "BEFORE",
            f"  Stack: {before_stack}",
            f"  Regs : {before_regs}",
            "",
            "AFTER",
            f"  Stack: {after_stack}",
            f"  Regs : {after_regs}",
            "",
            "KEY IDEA",
            f"  {self._concept_for(result.title.split()[0])}",
        ]
        self._write_trace(result.title, lines)

    def _concept_for(self, op: str) -> str:
        return {
            "PUSH": "PUSH grows the stack by placing a new value at the current top.",
            "POP": "POP removes the top value and copies it into a register.",
            "LOAD": "LOAD copies a register value to the stack without changing the register.",
            "STORE": "STORE removes the top stack value and saves it in a register.",
            "ADD": "Arithmetic instructions pop two operands, use the ALU, then push one result.",
            "SUB": "SUB uses the order a - b, where b was the top value.",
            "MUL": "MUL replaces two stack values with their product.",
            "DIV": "DIV uses integer division a // b and protects against divide-by-zero.",
            "CALL": "CALL uses the stack to remember where execution should return.",
            "RET": "RET removes the saved return marker from the stack.",
            "PEEK": "PEEK reads the top value but does not change stack size.",
            "ISEMPTY": "ISEMPTY checks whether the stack has zero elements.",
            "ISFULL": "ISFULL checks whether the stack has reached its capacity.",
        }.get(op, "The simulator decodes, validates, executes, and refreshes CPU state.")

    def _write_trace(self, title: str, lines: list[str]) -> None:
        self.trace_title.configure(text=title)
        self.trace.configure(state="normal")
        self.trace.delete("1.0", "end")
        self.trace.insert("1.0", "\n".join(lines))
        self.trace.configure(state="disabled")

    def _write_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        if text:
            self.log.insert("1.0", text)
        self.log.configure(state="disabled")

    def _append_log(self, line: str) -> None:
        self.history.append(line)
        self._write_log("\n".join(self.history[-80:]))

    def _show_error(self, message: str) -> None:
        self.cpu.flags["ERROR"] = True
        self._paint()
        self._set_status("ERROR", C["red"])
        self._write_trace("Instruction rejected", ["Parser/validator message:", f"  {message}"])
        self._append_log(f"{time.strftime('%H:%M:%S')}  ERROR    {message}")

    def _explain_idle(self) -> None:
        self._write_trace(
            "Ready for an instruction",
            [
                "Type one assembly instruction and press Run Step.",
                "",
                "Try:",
                "  PUSH 5",
                "  PUSH 2",
                "  ADD",
                "  STORE A",
                "",
                "Every step will show the decoded opcode, stack pointer movement, register changes, flags, and before/after state.",
            ],
        )

    def _set_status(self, text: str, color: str) -> None:
        self.status.configure(text=text, fg_color=color)


def main() -> None:
    StackRunnerApp().mainloop()


if __name__ == "__main__":
    main()
