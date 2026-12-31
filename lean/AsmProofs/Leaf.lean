import NoCompiler.ISA.AArch64.Typed.Checker.Soundness.Prog
import NoCompiler.Tactic

/-! Exported by `nocompiler safe check --export-lean` (AArch64). The record is a hint:
    `ISA.AArch64.Typed.Fn.check` re-checks it against the decoded image. -/

namespace NoCompiler.ISA.AArch64.Export.add
open NoCompiler NoCompiler.ISA.AArch64 NoCompiler.ISA.AArch64.Typed
open NoCompiler.Typed (Sig TokEnv rangeAll_succ rangeAll_zero)

/-- `add` (Safe) -/
def sig_add : Sig := { params := [0, 1], inRegs := [(0, ⟨0, [(1, 0)]⟩), (1, ⟨0, [(1, 1)]⟩)], borrow := [], take := [], pre := .tt, outVars := [], outRegs := [(0, ⟨0, [(1, 0), (1, 1)]⟩)], give := [], post := .tt, stack := 0 }

def facts_add_0 : List NoCompiler.Logic.Constr := ((.le ⟨0, []⟩ ⟨0, [(1, 14)]⟩)) :: ((.le ⟨0, []⟩ ⟨18446744073709551615, [(-1, 14)]⟩)) :: ((.dvd 16 ⟨0, [(1, 14)]⟩)) :: ((.le ⟨0, []⟩ ⟨0, [(1, 14)]⟩)) :: []
def ty_add_0 : Ty := { regs := [(0, ⟨0, [(1, 0)]⟩), (1, ⟨0, [(1, 1)]⟩), (19, ⟨0, [(1, 3)]⟩), (20, ⟨0, [(1, 4)]⟩), (21, ⟨0, [(1, 5)]⟩), (22, ⟨0, [(1, 6)]⟩), (23, ⟨0, [(1, 7)]⟩), (24, ⟨0, [(1, 8)]⟩), (25, ⟨0, [(1, 9)]⟩), (26, ⟨0, [(1, 10)]⟩), (27, ⟨0, [(1, 11)]⟩), (28, ⟨0, [(1, 12)]⟩), (29, ⟨0, [(1, 13)]⟩), (30, ⟨0, [(1, 2)]⟩), (31, ⟨0, [(1, 14)]⟩)], facts := facts_add_0 }

def ty_add_1 : Ty := { regs := [(0, ⟨0, [(1, 0), (1, 1)]⟩), (19, ⟨0, [(1, 3)]⟩), (20, ⟨0, [(1, 4)]⟩), (21, ⟨0, [(1, 5)]⟩), (22, ⟨0, [(1, 6)]⟩), (23, ⟨0, [(1, 7)]⟩), (24, ⟨0, [(1, 8)]⟩), (25, ⟨0, [(1, 9)]⟩), (26, ⟨0, [(1, 10)]⟩), (27, ⟨0, [(1, 11)]⟩), (28, ⟨0, [(1, 12)]⟩), (29, ⟨0, [(1, 13)]⟩), (30, ⟨0, [(1, 2)]⟩), (31, ⟨0, [(1, 14)]⟩)], facts := facts_add_0 }

set_option maxHeartbeats 0 in
set_option maxRecDepth 100000 in
/-- `add`: section .text offset 0x40000078, 2 instructions -/
def fn_add : Fn where
  sig := sig_add
  entry := 0x40000078#64
  size := 2
  regVar := [(30, 2), (19, 3), (20, 4), (21, 5), (22, 6), (23, 7), (24, 8), (25, 9), (26, 10), (27, 11), (28, 12), (29, 13), (31, 14)]
  loops := []
  fresh := 15
  types := [
    (0, ty_add_0),
    (1, ty_add_1)]

def code : Code := ⟨0x40000000#64, #[0xd2800060#32, 0xd2800081#32, 0x9400001c#32, 0xf1001c1f#32, 0x540000a1#32, 0x52800080#32, 0x10000121#32, 0xd45e0000#32, 0x14000004#32, 0x52800080#32, 0x50000121#32, 0xd45e0000#32, 0x52800400#32, 0x100001a1#32, 0xd45e0000#32, 0x53534150#32, 0x6461203a#32, 0x2c332864#32, 0x373d2934#32, 0x4146000a#32, 0x203a4c49#32, 0x28646461#32, 0x29342c33#32, 0x0a373d21#32, 0x00000000#32, 0xd503201f#32, 0x00020026#32, 0x00000000#32, 0x00000000#32, 0x00000000#32, 0x8b010000#32, 0xd65f03c0#32]⟩

set_option maxRecDepth 100000 in
theorem chk_add : fn_add.check code = true := by
  nocompiler_check

theorem meets_add (T : TokEnv) :
    Meets code [(fn_add.entry, 4 * fn_add.size)] fn_add.entry T sig_add :=
  Fn.check_sound fn_add code T chk_add

end NoCompiler.ISA.AArch64.Export.add
