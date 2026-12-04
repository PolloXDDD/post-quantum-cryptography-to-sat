import Init

namespace PublicGraph

inductive Op where
  | a | x

def value : Op -> Bool -> Bool -> Bool
  | .a, a, b => a && b
  | .x, a, b => xor a b

-- Signed tap into earlier wires. The environment is newest first.
structure Tap where
  index : Nat
  flip : Bool

def lookup : List Bool -> Nat -> Bool
  | [], _ => false
  | a :: _, 0 => a
  | _ :: rest, n+1 => lookup rest n

def readTap (e : List Bool) (t : Tap) : Bool :=
  xor (lookup e t.index) t.flip

structure Step where
  op : Op
  left : Tap
  right : Tap

def localCNF : Op -> Bool -> Bool -> Bool -> Bool
  | .a, a, b, z =>
    ((!a || !b || z) && (a || !z) && (b || !z))
  | .x, a, b, z =>
    ((a || b || !z) && (a || !b || z) &&
     (!a || b || z) && (!a || !b || !z))

theorem gate_iff (op : Op) (a b z : Bool) :
    Iff (localCNF op a b z = true) (z = value op a b) := by
  cases op <;> cases a <;> cases b <;> cases z <;> decide

def next (g : Step) (e : List Bool) : Bool :=
  value g.op (readTap e g.left) (readTap e g.right)

def run : List Step -> List Bool -> List Bool
  | [], _ => []
  | g :: gs, e =>
    let z := next g e
    z :: run gs (z :: e)

def Trace : List Step -> List Bool -> List Bool -> Prop
  | [], _, zs => zs = []
  | _ :: _, _, [] => False
  | g :: gs, e, z :: zs =>
    And (localCNF g.op (readTap e g.left) (readTap e g.right) z = true)
        (Trace gs (z :: e) zs)

-- The forward trace is the only legal trace for this input.
theorem trace_iff (gs : List Step) (e zs : List Bool) :
    Iff (Trace gs e zs) (zs = run gs e) := by
  induction gs generalizing e zs with
  | nil => rfl
  | cons g gs ih =>
    cases zs with
    | nil => simp [Trace, run]
    | cons z zs =>
      change Iff (And _ (Trace gs (z :: e) zs))
        (z :: zs = next g e :: run gs (next g e :: e))
      rw [gate_iff, ih]
      constructor
      · rintro ⟨h, htail⟩
        change z = next g e at h
        subst z
        rw [htail]
      · intro h
        cases h
        exact ⟨rfl, rfl⟩

-- Observable ports may be any projection, with fixed input in its closure.
theorem graph_iff {W : Type} (gs : List Step) (e : List Bool)
    (port : List Bool -> W) (y : W) :
    Iff (Exists fun zs => And (Trace gs e zs) (port zs = y))
        (port (run gs e) = y) := by
  constructor
  · rintro ⟨zs, ht, hy⟩
    rw [(trace_iff gs e zs).mp ht] at hy
    exact hy
  · intro hy
    exact ⟨run gs e, (trace_iff gs e _).mpr rfl, hy⟩

#check gate_iff
#check trace_iff
#check graph_iff
end PublicGraph
