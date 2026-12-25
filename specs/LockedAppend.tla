----------------------------- MODULE LockedAppend -----------------------------
(* Fixed protocol: exclusive lock covers create-if-missing, read, and write.
   Two writers share one day file. The lock serializes the whole RMW.
*)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS Writers

VARIABLES fileExists, entries, pc, lock

vars == <<fileExists, entries, pc, lock>>

Init ==
  /\ fileExists = FALSE
  /\ entries = <<>>
  /\ pc = [w \in Writers |-> "idle"]
  /\ lock = "none"

Acquire(w) ==
  /\ pc[w] = "idle"
  /\ lock = "none"
  /\ lock' = w
  /\ pc' = [pc EXCEPT ![w] = "locked"]
  /\ UNCHANGED <<fileExists, entries>>

CreateIfMissing(w) ==
  /\ pc[w] = "locked"
  /\ lock = w
  /\ fileExists' = TRUE
  /\ pc' = [pc EXCEPT ![w] = "ready"]
  /\ UNCHANGED <<entries, lock>>

WriteEntry(w) ==
  /\ pc[w] = "ready"
  /\ lock = w
  /\ entries' = Append(entries, w)
  /\ pc' = [pc EXCEPT ![w] = "wrote"]
  /\ UNCHANGED <<fileExists, lock>>

Release(w) ==
  /\ pc[w] = "wrote"
  /\ lock = w
  /\ lock' = "none"
  /\ pc' = [pc EXCEPT ![w] = "done"]
  /\ UNCHANGED <<fileExists, entries>>

Next ==
  \E w \in Writers: Acquire(w) \/ CreateIfMissing(w) \/ WriteEntry(w) \/ Release(w)

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ fileExists \in BOOLEAN
  /\ entries \in Seq(Writers)
  /\ pc \in [Writers -> {"idle", "locked", "ready", "wrote", "done"}]
  /\ lock \in Writers \cup {"none"}

BothDone == \A w \in Writers: pc[w] = "done"

NoLostAppend ==
  BothDone => \A w \in Writers: \E i \in 1..Len(entries): entries[i] = w

ExactlyOnce ==
  BothDone =>
    /\ Len(entries) = Cardinality(Writers)
    /\ \A w \in Writers: \E i \in 1..Len(entries): entries[i] = w

LockHeldByOwner ==
  lock # "none" => pc[lock] \in {"locked", "ready", "wrote"}

=============================================================================
