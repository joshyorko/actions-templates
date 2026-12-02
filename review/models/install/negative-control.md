# Install

TLC reached 10 states and 14 steps. The chart draws 7 states and 10 arrows.
The chart does not draw 1 steps that stay in one chart state.

## VisibleVersionAlwaysUsable breaks
The shortest path has 2 steps:
0. Previous version usable
1. request update: Downloading update
2. interrupt update: Update stopped, previous version usable

## PriorSelectionSurvivesFailure breaks
The shortest path has 2 steps:
0. Previous version usable
1. request update: Downloading update
2. interrupt update: Update stopped, previous version usable

## NoDeadlock breaks
The shortest path has 2 steps:
0. Previous version usable
1. request update: Downloading update
2. interrupt update: Update stopped, previous version usable

## Rules that hold
OnlyVerifiedCandidateCanBeCached, PriorVerifiedBytesRetained, PartialDownloadIsPrivate
