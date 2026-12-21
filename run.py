#!/usr/bin/env python3
"""
6502py emulator

Memory map
  $0000-$FFFF  64K flat RAM
  ROM image    loaded at ROM_BASE ($8000), reset vector read from $FFFC
  CON_BASE..   40x25 text console ($6000-$63E7 by default)

Usage:  python emu.py [build/boot.bin]
"""
import sys
import tkinter as tk

from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler

ROM_FILE = sys.argv[1] if len(sys.argv) > 1 else "build/boot.bin"
ROM_BASE = 0x8000

CON_BASE = 0x6000
COLS, ROWS = 40, 25
CON_SIZE = COLS * ROWS 

TICK_MS = 20


class Machine:
    def __init__(self):
        self.mpu = MPU()
        self.dis = Disassembler(self.mpu)
        self.halted = False
        self.reset()

    def reset(self):
        with open(ROM_FILE, "rb") as f:
            rom = f.read()
        m = self.mpu
        m.memory = [0] * 0x10000
        m.memory[ROM_BASE:ROM_BASE + len(rom)] = list(rom)
        m.reset()
        m.pc = m.memory[0xFFFC] | (m.memory[0xFFFD] << 8)
        self.halted = False

    def step(self):
        m = self.mpu
        pc = m.pc
        m.step()
        if m.pc == pc:
            self.halted = True
        return not self.halted

    def run(self, n):
        for _ in range(n):
            if not self.step():
                return False
        return True

    def next_instr(self):
        try:
            _, text = self.dis.instruction_at(self.mpu.pc)
            return text
        except Exception:
            return "???"


class App:
    def __init__(self, root):
        self.root = root
        self.m = Machine()
        self.running = False
        self.last_con = None

        root.title("6502py")
        root.configure(bg="#1b1b1b")

        mono = ("DejaVu Sans Mono", 14)

        self.con = tk.Text(
            root, width=COLS, height=ROWS, bg="#000000", fg="#33ff66",
            font=mono, state="disabled", cursor="arrow", relief="flat",
            wrap="none", padx=10, pady=10, highlightthickness=0,
        )
        self.con.grid(row=0, column=0, rowspan=2, padx=10, pady=10)

        side = tk.Frame(root, bg="#1b1b1b")
        side.grid(row=0, column=1, sticky="n", padx=(0, 10), pady=10)

        self.regs = tk.Label(
            side, justify="left", anchor="w", bg="#1b1b1b", fg="#dddddd",
            font=("DejaVu Sans Mono", 11), width=30,
        )
        self.regs.pack(anchor="w")

        btns = tk.Frame(side, bg="#1b1b1b")
        btns.pack(anchor="w", pady=8)
        self.btn_run = tk.Button(btns, text="Run", width=7, command=self.toggle_run)
        self.btn_run.pack(side="left", padx=2)
        tk.Button(btns, text="Step", width=7, command=self.do_step).pack(side="left", padx=2)
        tk.Button(btns, text="Reset", width=7, command=self.do_reset).pack(side="left", padx=2)

        tk.Label(side, text="instructions per tick", bg="#1b1b1b", fg="#aaaaaa").pack(anchor="w")
        self.speed = tk.Scale(
            side, from_=1, to=20000, orient="horizontal", length=240,
            bg="#1b1b1b", fg="#dddddd", highlightthickness=0,
        )
        self.speed.set(50)
        self.speed.pack(anchor="w")

        self.status = tk.Label(
            root, anchor="w", bg="#1b1b1b", fg="#888888",
            text=f"{ROM_FILE}  |  console ${CON_BASE:04X}-${CON_BASE + CON_SIZE - 1:04X}",
        )
        self.status.grid(row=1, column=1, sticky="sw", padx=(0, 10), pady=10)

        self.refresh()
        self.tick()

    def toggle_run(self):
        if self.m.halted:
            return
        self.running = not self.running
        self.btn_run.config(text="Pause" if self.running else "Run")

    def do_step(self):
        self.running = False
        self.btn_run.config(text="Run")
        self.m.step()
        self.refresh()

    def do_reset(self):
        self.running = False
        self.btn_run.config(text="Run")
        try:
            self.m.reset()
        except OSError as e:
            self.status.config(text=f"reset failed: {e}")
        self.last_con = None
        self.refresh()

    def tick(self):
        if self.running:
            if not self.m.run(self.speed.get()):
                self.running = False
                self.btn_run.config(text="Run")
        self.refresh()
        self.root.after(TICK_MS, self.tick)

    def refresh(self):
        self.draw_console()
        self.draw_regs()

    def draw_console(self):
        mem = self.m.mpu.memory[CON_BASE:CON_BASE + CON_SIZE]
        if mem == self.last_con:
            return
        self.last_con = list(mem)
        lines = []
        for r in range(ROWS):
            row = mem[r * COLS:(r + 1) * COLS]
            lines.append("".join(
                chr(b) if 0x20 <= b < 0x7F else (" " if b == 0 else ".")
                for b in row
            ))
        self.con.config(state="normal")
        self.con.delete("1.0", "end")
        self.con.insert("1.0", "\n".join(lines))
        self.con.config(state="disabled")

    def draw_regs(self):
        m = self.m.mpu
        names = "NV-BDIZC"
        flags = "".join(
            n if m.p & (0x80 >> i) else n.lower() for i, n in enumerate(names)
        )
        state = "HALTED (jump-to-self)" if self.m.halted else ("running" if self.running else "paused")
        self.regs.config(text=(
            f"PC  ${m.pc:04X}\n"
            f"A   ${m.a:02X}   X ${m.x:02X}   Y ${m.y:02X}\n"
            f"SP  $01{m.sp:02X}\n"
            f"P   {flags}  (${m.p:02X})\n"
            f"cycles {m.processorCycles}\n\n"
            f"next: {self.m.next_instr()}\n\n"
            f"{state}"
        ))


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()