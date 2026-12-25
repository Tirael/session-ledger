---------------------------- MODULE DuplicateTurn ----------------------------
(* Fixed protocol: skip the append when turn_id is already in the day file. *)
EXTENDS Naturals, Sequences, TLC

CONSTANTS Invocations

VARIABLES entries, done

vars == <<entries, done>>

Init ==
  /\ entries = <<>>
  /\ done = 0

Log ==
  /\ done < Invocations
  /\ IF \E i \in 1..Len(entries): entries[i] = "turn-1"
        THEN entries' = entries
        ELSE entries' = Append(entries, "turn-1")
  /\ done' = done + 1

Next == Log

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ entries \in Seq({"turn-1"})
  /\ done \in 0..Invocations

AtMostOneEntryPerTurn ==
  done = Invocations => Len(entries) <= 1

ExactlyOneWhenDone ==
  done = Invocations => Len(entries) = 1

=============================================================================
