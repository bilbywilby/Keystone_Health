# Mermaids Anti-Entropy State Synchronization & CI Profiling

## Overview
This skill provides the architecture and TypeScript implementation patterns for decentralized anti-entropy state synchronization, vector clock reconciliation, randomized network partition fuzz testing, and CI performance gating.

## Core Components
1. **ReplicaNode State Machine**: Manages key-value versioning with vector clocks and Last-Write-Wins (LWW) or clock dominance reconciliation.
2. **Network Simulator**: Simulates lossy communication, variable packet delays, and packet drops using a seeded pseudo-random number generator for deterministic testing.
3. **CI Profiling Gate**: Evaluates benchmark duration and convergence cycles against strict thresholds, exiting with status 1 on performance regression.

## Usage Guidelines
- Ensure vector clocks track causal history accurately across concurrent updates.
- Keep fuzz tests deterministic by utilizing seeded LCG randomizers.
- Enforce strict CI performance thresholds to catch synchronization regressions before merge.
