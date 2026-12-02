--------------------------- MODULE Review ---------------------------
EXTENDS Naturals, FiniteSets

VARIABLES doc, response, reply, observed
vars == <<doc, response, reply, observed>>
Keys == {"a", "b"}
Choices == {"confirmed", "returned"}
Actors == {"reviewer", "agent"}
Versions == {1, 3}

Init == /\ doc = [phase |-> "flagged", rev |-> 1, journal |-> {}, exports |-> {}]
        /\ response = "ready" /\ reply = "none"
        /\ observed = [authorized |-> TRUE, fresh |-> TRUE, replay |-> TRUE,
                       conflict |-> TRUE]

Submit ==
  \E key \in Keys, choice \in Choices, expected \in Versions, actor \in Actors :
    LET r == [key |-> key, choice |-> choice, rev |-> expected, actor |-> actor]
        known == \E a \in doc.journal : a.key = key
        verdict == CASE actor # "reviewer" -> "denied"
                     [] r \in doc.journal -> "replayed"
                     [] known -> "key conflict"
                     [] expected # doc.rev \/ doc.phase # "flagged" -> "refresh"
                     [] OTHER -> "recorded"
    IN /\ response' = verdict
       /\ reply' = CASE verdict = "recorded" -> r
                         [] verdict = "replayed" -> CHOOSE a \in doc.journal : a.key = key
                         [] OTHER -> "none"
       /\ doc' = IF verdict = "recorded"
                 THEN [doc EXCEPT !.journal = @ \cup {r}, !.phase = choice,
                                  !.rev = @ + 1]
                 ELSE doc
       /\ observed' = [
            authorized |-> (actor # "reviewer" => (doc' = doc /\ response' = "denied")),
            fresh |-> (expected # doc.rev => doc' = doc),
            replay |-> (actor = "reviewer" /\ r \in doc.journal
                         => (doc' = doc /\ response' = "replayed" /\ reply' = r)),
            conflict |-> (actor = "reviewer" /\ known /\ r \notin doc.journal
                           => (doc' = doc /\ response' = "key conflict"))]

Resubmit == /\ doc.phase = "returned" /\ doc.rev = 2
            /\ doc' = [doc EXCEPT !.phase = "flagged", !.rev = @ + 1]
            /\ response' = "ready"
            /\ reply' = "none" /\ UNCHANGED observed

Export == /\ IF doc.phase = "confirmed"
             THEN /\ doc' = [doc EXCEPT !.exports = @ \cup {doc.rev}]
                  /\ response' = "receipt"
             ELSE /\ UNCHANGED doc /\ response' = "review required"
          /\ reply' = "none" /\ UNCHANGED observed

Next == Submit \/ Resubmit \/ Export
Spec == Init /\ [][Next]_vars

OnlyReviewerDecides == observed.authorized
StaleRequestPreservesInvoice == observed.fresh
ExactRetryReturnsPriorDecision == observed.replay
ChangedRequestCannotReuseKey == observed.conflict

ExportRequiresHumanConfirmation ==
  \A v \in doc.exports :
    \E r \in doc.journal :
      r.actor = "reviewer" /\ r.choice = "confirmed" /\ r.rev + 1 = v

AtMostOneExportPerInvoice == Cardinality(doc.exports) <= 1
OneDecisionPerRevision ==
  \A a, b \in doc.journal : a.rev = b.rev => a = b
=====================================================================
