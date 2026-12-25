------------------------------ MODULE FixLatest ------------------------------
(* Fixed protocol: rewrite the tail only when it still belongs to this turn. *)
EXTENDS Naturals, Sequences, TLC

VARIABLES entries, pcA, pcB, lock

vars == <<entries, pcA, pcB, lock>>

Init ==
  /\ entries = <<>>
  /\ pcA = "idle"
  /\ pcB = "idle"
  /\ lock = "none"

ALock ==
  /\ pcA = "idle"
  /\ lock = "none"
  /\ lock' = "A"
  /\ pcA' = "locked"
  /\ UNCHANGED <<entries, pcB>>

AAppend ==
  /\ pcA = "locked"
  /\ lock = "A"
  /\ entries' = Append(entries, [who |-> "A", turn |-> "ta"])
  /\ pcA' = "appended"
  /\ lock' = "none"
  /\ UNCHANGED pcB

BLock ==
  /\ pcB = "idle"
  /\ lock = "none"
  /\ lock' = "B"
  /\ pcB' = "locked"
  /\ UNCHANGED <<entries, pcA>>

BAppend ==
  /\ pcB = "locked"
  /\ lock = "B"
  /\ entries' = Append(entries, [who |-> "B", turn |-> "tb"])
  /\ pcB' = "done"
  /\ lock' = "none"
  /\ UNCHANGED pcA

AFixLock ==
  /\ pcA = "appended"
  /\ lock = "none"
  /\ lock' = "A"
  /\ pcA' = "fixing"
  /\ UNCHANGED <<entries, pcB>>

AFixLatest ==
  /\ pcA = "fixing"
  /\ lock = "A"
  /\ Len(entries) > 0
  /\ LET last == entries[Len(entries)]
     IN IF last.who = "A" /\ last.turn = "ta"
           THEN entries' = [entries EXCEPT ![Len(entries)].who = "A-fixed"]
           ELSE UNCHANGED entries
  /\ pcA' = "done"
  /\ lock' = "none"
  /\ UNCHANGED pcB

Next == ALock \/ AAppend \/ BLock \/ BAppend \/ AFixLock \/ AFixLatest

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ entries \in Seq([who: {"A", "B", "A-fixed"}, turn: {"ta", "tb"}])
  /\ pcA \in {"idle", "locked", "appended", "fixing", "done"}
  /\ pcB \in {"idle", "locked", "done"}
  /\ lock \in {"none", "A", "B"}

BothDone == pcA = "done" /\ pcB = "done"

BSurvives ==
  BothDone => \E i \in 1..Len(entries): entries[i].who = "B"

APresent ==
  BothDone => \E i \in 1..Len(entries): entries[i].turn = "ta"

=============================================================================
