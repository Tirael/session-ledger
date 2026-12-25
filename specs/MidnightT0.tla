------------------------------ MODULE MidnightT0 ------------------------------
(* Fixed protocol: recover T0 from the registry or from earlier day files,
   not only from today's file.
*)
EXTENDS Naturals, Sequences, TLC

VARIABLES day, day1, day2, registryT0, pc, turn, recoveredT0

vars == <<day, day1, day2, registryT0, pc, turn, recoveredT0>>

Entry == [session: {"s"}, t0: {"known", "none"}, since: {"zero", "later", "unknown"}]

Init ==
  /\ day = 1
  /\ day1 = <<>>
  /\ day2 = <<>>
  /\ registryT0 = "none"
  /\ pc = "idle"
  /\ turn = 0
  /\ recoveredT0 = "none"

LogFirst ==
  /\ pc = "idle"
  /\ turn = 0
  /\ day = 1
  /\ day1' = Append(day1, [session |-> "s", t0 |-> "known", since |-> "zero"])
  /\ registryT0' = "known"
  /\ turn' = 1
  /\ pc' = "logged"
  /\ UNCHANGED <<day, day2, recoveredT0>>

CrossMidnight ==
  /\ pc = "logged"
  /\ turn = 1
  /\ day = 1
  /\ day' = 2
  /\ pc' = "idle"
  /\ UNCHANGED <<day1, day2, registryT0, turn, recoveredT0>>

LogSecond ==
  /\ pc = "idle"
  /\ turn = 1
  /\ day = 2
  /\ LET fromDay1 == IF \E i \in 1..Len(day1): day1[i].t0 = "known"
                        THEN "known" ELSE "none"
         t0 == IF registryT0 = "known" THEN "known" ELSE fromDay1
         since == IF t0 = "known" THEN "later" ELSE "unknown"
     IN /\ recoveredT0' = t0
        /\ day2' = Append(day2, [session |-> "s", t0 |-> t0, since |-> since])
  /\ turn' = 2
  /\ pc' = "done"
  /\ UNCHANGED <<day, day1, registryT0>>

Next == LogFirst \/ CrossMidnight \/ LogSecond

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ day \in {1, 2}
  /\ day1 \in Seq(Entry)
  /\ day2 \in Seq(Entry)
  /\ registryT0 \in {"known", "none"}
  /\ pc \in {"idle", "logged", "done"}
  /\ turn \in 0..2
  /\ recoveredT0 \in {"known", "none"}

SecondTurnHasT0 == pc = "done" => recoveredT0 = "known"

SecondTurnSinceKnown == pc = "done" => day2[1].since # "unknown"

=============================================================================
