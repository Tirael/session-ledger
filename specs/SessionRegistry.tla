--------------------------- MODULE SessionRegistry ---------------------------
(* Fixed protocol: generated session_id is stored in session-ledger/.sessions.yaml
   under the conversation key. A restart clears memory and recovers the id
   from that registry.
*)
EXTENDS Naturals, Sequences, TLC

CONSTANTS MaxTurns

VARIABLES entries, memId, registry, pc, turns, nextId

vars == <<entries, memId, registry, pc, turns, nextId>>

Init ==
  /\ entries = <<>>
  /\ memId = 0
  /\ registry = 0
  /\ pc = "idle"
  /\ turns = 0
  /\ nextId = 1

RecoverOrGenerate ==
  /\ pc = "idle"
  /\ turns < MaxTurns
  /\ IF registry # 0
        THEN /\ memId' = registry
             /\ UNCHANGED <<registry, nextId>>
        ELSE /\ memId' = nextId
             /\ registry' = nextId
             /\ nextId' = nextId + 1
  /\ pc' = "identified"
  /\ UNCHANGED <<entries, turns>>

Log ==
  /\ pc = "identified"
  /\ entries' = Append(entries, memId)
  /\ turns' = turns + 1
  /\ pc' = "logged"
  /\ UNCHANGED <<memId, registry, nextId>>

NextTurn ==
  /\ pc = "logged"
  /\ turns < MaxTurns
  /\ pc' = "idle"
  /\ UNCHANGED <<entries, memId, registry, turns, nextId>>

Restart ==
  /\ pc \in {"idle", "logged"}
  /\ turns > 0
  /\ turns < MaxTurns
  /\ memId' = 0
  /\ pc' = "idle"
  /\ UNCHANGED <<entries, registry, turns, nextId>>

Done ==
  /\ pc = "logged"
  /\ turns = MaxTurns
  /\ pc' = "done"
  /\ UNCHANGED <<entries, memId, registry, turns, nextId>>

Next == RecoverOrGenerate \/ Log \/ NextTurn \/ Restart \/ Done

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ entries \in Seq(0..3)
  /\ memId \in 0..3
  /\ registry \in 0..3
  /\ pc \in {"idle", "identified", "logged", "done"}
  /\ turns \in 0..MaxTurns
  /\ nextId \in 1..4

StableSessionId ==
  (pc = "done") => \A i, j \in 1..Len(entries): entries[i] = entries[j]

=============================================================================
