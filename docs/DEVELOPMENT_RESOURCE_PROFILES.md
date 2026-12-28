# Reusable local development workload profiles

`tools/Invoke-DevWorkload.ps1` runs a local build or test command with an explicit workload profile. It can be reused for other PowerShell projects by pointing `-FilePath` and `-ArgumentList` at that project's command. It was smoke-tested on Windows for both worker limits, caller-environment restoration, and child exit-code propagation.

## Normal profile

Use `-Profile Normal` when the PC is idle or lightly used. It sets common build and numerical-library worker variables to four and runs the child process at Below Normal priority.

## Gaming profile

Use `-Profile Gaming` while playing a game or running another demanding application. It sets common worker variables to one and runs the child process at Idle priority.

Examples:

```powershell
.\tools\Invoke-DevWorkload.ps1 -Profile Normal -FilePath python.exe -ArgumentList @('-m','unittest','discover','-s','tests','-v')
.\tools\Invoke-DevWorkload.ps1 -Profile Gaming -FilePath python.exe -ArgumentList @('-m','compileall','-q','.')
```

Choose the profile explicitly. The helper does not detect games, change Windows power settings, modify unrelated processes, or terminate anything. Worker environment variables are advisory; a tool that ignores them may still choose its own concurrency. The helper restores the caller's environment after the child exits.
