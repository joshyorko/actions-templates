--------------------------- MODULE Install ---------------------------
EXTENDS Naturals
VARIABLES active, cache, stage, bytes, lastGood, cachedValid
vars == <<active, cache, stage, bytes, lastGood, cachedValid>>

Init == /\ active = 1 /\ cache = {1} /\ lastGood = 1 /\ cachedValid = TRUE
        /\ stage = "idle" /\ bytes = "empty"

Start == /\ active = 1 /\ stage \in {"idle", "stopped"}
         /\ stage' = "downloading" /\ bytes' = "partial"
         /\ UNCHANGED <<active, cache, lastGood, cachedValid>>

Receive == /\ stage = "downloading" /\ stage' = "received"
           /\ bytes' \in {"valid", "invalid"}
           /\ UNCHANGED <<active, cache, lastGood, cachedValid>>

Check == /\ stage = "received"
         /\ IF bytes = "valid"
            THEN /\ stage' = "verified" /\ bytes' = bytes
            ELSE /\ stage' = "stopped" /\ bytes' = "empty"
         /\ UNCHANGED <<active, cache, lastGood, cachedValid>>

Cache == /\ stage = "verified" /\ cache' = cache \cup {2}
         /\ cachedValid' = (bytes = "valid")
         /\ stage' = "cached" /\ bytes' = "empty"
         /\ UNCHANGED <<active, lastGood>>

Activate == /\ stage = "cached" /\ 2 \in cache
            /\ active' = 2 /\ lastGood' = 2
            /\ stage' = "idle" /\ UNCHANGED <<cache, bytes, cachedValid>>

Interrupt == /\ stage \in {"downloading", "received", "verified", "cached"}
             /\ stage' = "stopped" /\ bytes' = "empty"
             /\ UNCHANGED <<active, cache, lastGood, cachedValid>>

RetryCached == /\ active = 1 /\ stage = "stopped" /\ 2 \in cache
               /\ stage' = "cached" /\ UNCHANGED <<active, cache, bytes, lastGood, cachedValid>>

Done == /\ active = 2 /\ UNCHANGED vars

Next == Start \/ Receive \/ Check \/ Cache \/ Activate \/ Interrupt \/ RetryCached \/ Done
Spec == Init /\ [][Next]_vars

VisibleVersionAlwaysUsable == active \in cache /\ (active = 2 => cachedValid)
PriorSelectionSurvivesFailure == stage = "stopped" => active = lastGood
OnlyVerifiedCandidateCanBeCached == 2 \in cache => cachedValid
PriorVerifiedBytesRetained == 1 \in cache
PartialDownloadIsPrivate == bytes \in {"partial", "invalid"} => active = 1
======================================================================
