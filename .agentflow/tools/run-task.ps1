<#
.SYNOPSIS
  Launch one worker attempt for one task and track its process state.

.EXAMPLE
  .agentflow\tools\run-task.ps1 T-007 codex          # launch a developer or tester task in a visible window
  .agentflow\tools\run-task.ps1 T-007 -Manual        # same gate and preparation, no process: a human starts the tool
  .agentflow\tools\run-task.ps1 -Status              # process state of the last attempt of every task
  .agentflow\tools\run-task.ps1 -Limits              # last usage-limit hit per tool, with the log line
  .agentflow\tools\run-task.ps1 -Wait [T-007,T-008]  # block until a task finishes (no ids: every running one), print one line
  .agentflow\tools\run-task.ps1 T-007 -Stop          # end a worker (whole process tree), release the lock
  .agentflow\tools\run-task.ps1 T-007 -MarkFinished  # a manual attempt has finished
  .agentflow\tools\run-task.ps1 T-007 codex -Cause task-file   # a new attempt says why the last one failed
  .agentflow\tools\run-task.ps1 T-007 -Accept        # verify, merge, ledger done, full suite, cleanup; stops at the first failure, can be repeated
  .agentflow\tools\run-task.ps1 T-007 -Cleanup       # remove the worktree and branch of a finished task; unmerged work is archived first

.DESCRIPTION
  Rules: .agentflow/protocol.md, sections "Runtime state" and "Launching workers".
  Task File parsing, preflight and end-of-attempt checks: .agentflow/tools/gate.py. This script does the side effects:
  worktrees and checkouts, environment, windows, processes, docs\tasks\.runtime\T-NNN.json (attempt history).
  Tool command lines in $Tools are defaults: verify them once against your installed versions.
  Machine settings are environment variables, not edits of $Tools:
    AGENTFLOW_CODEX       codex executable; wildcards allowed, the newest match wins
    AGENTFLOW_CODEX_ARGS  extra codex exec arguments, space-separated (for example: -m <model>)
    AGENTFLOW_LEAN=0      start workers with your full personal setup (MCP servers, plugins, skills, hooks); default: only what Needs: names
    AGENTFLOW_WINDOW      Minimized (default: in the taskbar, does not cover your work) | Normal | Hidden
    AGENTFLOW_STATS       folder of the machine-wide AI statistics; its collector runs after every attempt
    AGENTFLOW_AGY_SETTINGS  Antigravity CLI settings file (default %USERPROFILE%\.gemini\antigravity-cli\settings.json)
  -Wait exit codes: 0 a task finished or needs attention (limit, stuck, quiet), 3 timeout (-TimeoutMin), 4 nothing to wait for.
#>
param(
  [Parameter(Position = 0)][string]$TaskId,
  [Parameter(Position = 1)][ValidateSet('codex', 'claude', 'agy')][string]$Tool,
  [switch]$Status,
  [switch]$Limits,
  [switch]$Wait,
  [int]$PollSec = 30,
  [int]$TimeoutMin = 0,
  [int]$GraceSec = 20,
  [int]$StuckMin = 5,
  [ValidateSet('model', 'task-file', 'template', 'limit', 'environment', 'owner', 'defect')][string]$Cause,
  [switch]$Accept,
  [switch]$Fix,
  [switch]$Stop,
  [switch]$MarkFinished,
  [switch]$Cleanup,
  [switch]$Manual,
  [switch]$Worker
)
$ErrorActionPreference = 'Stop'
$flow = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path   # .agentflow/: template-owned
$root = Split-Path $flow -Parent                              # project root: code and docs/
$rtDir = Join-Path $root 'docs\tasks\.runtime'
New-Item -ItemType Directory -Force $rtDir | Out-Null
$env:PYTHONUTF8 = '1'
try { [Console]::OutputEncoding = [Console]::InputEncoding = $OutputEncoding = [Text.UTF8Encoding]::new($false) } catch {}   # git and Python write UTF-8; read as cp866, a Cyrillic file name is "not found"

$codexExe = 'codex'
if ($env:AGENTFLOW_CODEX) {   # machine override; wildcards allowed, newest match wins
  $m = Get-Item $env:AGENTFLOW_CODEX -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
  $codexExe = if ($m) { $m.FullName } else { $env:AGENTFLOW_CODEX }
}
$codexArgs = @(if ($env:AGENTFLOW_CODEX_ARGS) { $env:AGENTFLOW_CODEX_ARGS.Trim() -split '\s+' })

# Workers start with the minimum: no MCP servers, plugins, skills, or hooks of the human, only the built-in tools. Needs: in the
# Task File adds what it names. Measured 2026-12-27 (claude 2.1.319, codex 0.180): first call 48.7k -> 12.1k and 23k -> 8k tokens.
$lean = $env:AGENTFLOW_LEAN -ne '0'
function Get-CodexLean($need) {
  if (-not $lean) { return @() }
  $on = @(& $codexExe features list 2>$null | ForEach-Object { $f = "$_".Trim() -split '\s+'; if ($f[-1] -eq 'true') { $f[0] } })   # an unknown feature name is an error, and the list differs per version
  $drop = 'plugins', 'apps', 'memories', 'hooks', 'in_app_browser', 'browser_use', 'browser_use_external', 'computer_use', 'image_generation', 'goals', 'sleep_tool', 'tool_suggest', 'multi_agent'
  @(foreach ($f in $drop) { if ($f -in $on) { '--disable', $f } }) +
  @(if ((& $codexExe exec --help 2>$null) -match '--no-subagents') { '--no-subagents' }) +
  @('-c', 'skills.include_instructions=false', '-c', 'approval_policy=never') + @(if (-not $need.web) { '-c', 'web_search=disabled' }) +
  @(foreach ($s in @($need.off)) { if ($s) { '-c', "mcp_servers.$s.enabled=false" } })   # one by one: mcp_servers={} adds to the config, it does not empty it
}
function Get-CodexArgs($l) {   # AGENTFLOW_CODEX_ARGS without the model / effort the task sets itself (the task wins)
  $out = [Collections.Generic.List[string]]::new()
  for ($i = 0; $i -lt $codexArgs.Count; $i++) {
    $x = $codexArgs[$i]
    if ($l.model -and $x -in '-m', '--model') { $i++; continue }
    if ($l.model -and $x -like '--model=*') { continue }
    if ($l.effort -and $x -in '-c', '--config' -and $codexArgs[$i + 1] -like 'model_reasoning_effort=*') { $i++; continue }
    $out.Add($x)
  }
  @($out) + @(if ($l.model) { '-m', $l.model }) + @(if ($l.effort) { '-c', "model_reasoning_effort=`"$($l.effort)`"" })
}
function Get-ModelArgs($l) { @(if ($l.model) { '--model', $l.model }) + @(if ($l.effort) { '--effort', $l.effort }) }   # claude, agy
# Two shell tools cost 3.5k tokens in every call, and workers hardly use PowerShell: with Git Bash, "pwsh" from there is enough.
$gitBash = $env:CLAUDE_CODE_GIT_BASH_PATH
for ($d = (Get-Command git -ErrorAction SilentlyContinue).Source; $d -and -not $gitBash; $d = Split-Path $d) {   # <git>\cmd\git.exe or <git>\mingw64\bin\git.exe
  if (Test-Path (Join-Path $d 'bin\bash.exe')) { $gitBash = Join-Path $d 'bin\bash.exe' } }
$claudeShell = ($IsWindows -and -not ($gitBash -and (Test-Path $gitBash))) ? 'Bash,PowerShell' : 'Bash'
function Get-ClaudeLean($need, $mcp) {
  if (-not $lean) { return @() }
  @('--strict-mcp-config', '--setting-sources', 'project,local', '--disable-slash-commands',
    '--tools', ("Read,Edit,Write,Grep,Glob,$claudeShell" + $(if ($need.web) { ',WebSearch,WebFetch' }))) + @(if ($mcp) { '--mcp-config', $mcp })
}
# pipe = output goes through Show-Line into the window and the log (non-interactive mode). Interactive tools (pipe = $false) keep
# the window until a human exits them; the log is a transcript. args: $t the task (gate.py task), $brief the rules file, $mcp a config file or $null.
# Order for the prompt cache: tools, brief, project rules, then the task; nothing task-specific comes before it.
# Tester: review isolation. It runs in a disposable checkout; codex is sandboxed to it plus the main tasks\ folder (for its
# "## Result" and evidence); claude cannot be sandboxed, so the end-of-attempt check catches changes.
# Model and effort ($t.launch: .agentflow/tools/models.json and the owner's policy via gate.py) are added only when set.
$Tools = @{
  codex  = @{ exe = $codexExe; pipe = $true; stdin = $true   # the prompt "-" is read from stdin: brief, then the task
              args = { param($t, $brief, $mcp)
                @('exec') + (Get-CodexLean $t.launch.needs) + (Get-CodexArgs $t.launch) + $(if ($t.role -eq 'developer') { @('--sandbox', 'danger-full-access') }
                else { @('--sandbox', 'workspace-write', '--add-dir', (Join-Path $root 'docs\tasks'), '-c', 'sandbox_workspace_write.network_access=true') }) + @('-') } }
  claude = @{ exe = 'claude'; pipe = $true; json = $true
              args = { param($t, $brief, $mcp)
                @('-p', $t.workerPrompt, '--output-format', 'stream-json', '--verbose', '--append-system-prompt-file', $brief, '--exclude-dynamic-system-prompt-sections') +
                $(if ($t.role -eq 'developer') { @('--dangerously-skip-permissions') }
                  else { @('--add-dir', (Join-Path $root 'docs\tasks'), '--allowedTools', ((@('Read', 'Grep', 'Glob', 'Bash', 'PowerShell', 'Edit', 'Write') + @($t.launch.needs.mcp | Where-Object { $_ } | ForEach-Object { "mcp__$_" }) + @(if ($t.launch.needs.web) { 'WebSearch', 'WebFetch' })) -join ',')) }) +
                (Get-ClaudeLean $t.launch.needs $mcp) + (Get-ModelArgs $t.launch) } }
  agy    = @{ exe = 'agy'; pipe = $false       # -i only: -p prints nothing until the end
              args = { param($t, $brief, $mcp) $p = "Read $brief first: it holds all your rules.`n$($t.workerPrompt)"
                $(if ($t.role -eq 'developer') { @('-i', $p, '--dangerously-skip-permissions') } else { @('-i', $p) }) + (Get-ModelArgs $t.launch) } }
}
function Format-Event([string]$line) {   # one claude stream-json event -> readable lines for the window; the log keeps the event
  if (-not $line.StartsWith('{')) { return $line }
  try { $e = ConvertFrom-Json $line -AsHashtable -Depth 100 } catch { return $line.Substring(0, [Math]::Min(200, $line.Length)) }
  $cut = { param($s, $n) $s = ("$s" -replace '\s+', ' ').Trim(); if ($s.Length -gt $n) { $s.Substring(0, $n) + '...' } else { $s } }
  switch ($e.type) {
    'system' { if ($e.subtype -eq 'init') { "session $($e.session_id)  model $($e.model)  tools $(@($e.tools).Count)" } elseif ($e.subtype -eq 'api_retry') { "retry after an API error: $(& $cut $e.error 120)" } }
    'assistant' { foreach ($c in @($e.message.content)) {
        if ($c.type -eq 'text') { $c.text }
        elseif ($c.type -eq 'tool_use') { $in = $c.input; "> $($c.name): $(& $cut $(if ($in.command) { $in.command } elseif ($in.file_path) { $in.file_path } elseif ($in.pattern) { $in.pattern } else { $in | ConvertTo-Json -Compress -Depth 5 }) 160)" } } }
    'user' { foreach ($c in @($e.message.content)) { if ($c -is [Collections.IDictionary] -and $c.is_error) { "  ! $(& $cut $(if ($c.content -is [string]) { $c.content } else { @($c.content)[0].text }) 200)" } } }
    'rate_limit_event' { if ($e.rate_limit_info.status -ne 'allowed') { "limit $($e.rate_limit_info.rateLimitType): $($e.rate_limit_info.status)" } }
    'result' { "end: $($e.subtype), $($e.num_turns) turns, $([int]($e.duration_ms / 1000)) s$(if ($e.is_error) { ": $(& $cut $e.result 200)" })" }
  }
}

function Format-Utc($d) { if ($d -is [DateTime]) { $d.ToUniversalTime().ToString('s') + 'Z' } else { "$d" } }   # ConvertFrom-Json turns ISO text into a date, printed in the local style
function Get-McpFile([string]$id) {   # it can hold the human's keys: outside the project, one per task, gone as soon as the tool has read it
  $h = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($root.ToLower()))).Substring(0, 10)
  Join-Path ([IO.Path]::GetTempPath()) "agentflow-mcp-$h-$id.json"
}
function Now { [DateTime]::UtcNow.ToString('s') + 'Z' }
function Invoke-Gate([string]$cmd, [string]$id, [string[]]$more = @()) {   # .agentflow/tools/gate.py -> object; exit 2 = gate error
  $out = Join-Path $rtDir "$([IO.Path]::GetFileName($id)).gate.$PID.$([guid]::NewGuid().ToString('N').Substring(0, 8)).json"   # unique: -Wait and the worker window call it at once
  $msg = & python (Join-Path $flow 'tools\gate.py') $cmd $id @more --out $out 2>&1
  if ($LASTEXITCODE -ge 2 -or -not (Test-Path $out)) { throw "gate.py $cmd ${id}: $msg" }
  try { Get-Content $out -Raw -Encoding utf8 | ConvertFrom-Json } finally { Remove-Item $out -ErrorAction SilentlyContinue }
}
# State: docs\tasks\.runtime\T-NNN.json = { taskId, attempts: [...] }. Attempts are appended, never overwritten.
function Read-Rt([string]$id) {
  $p = Join-Path $rtDir "$id.json"
  if (Test-Path $p) { Get-Content $p -Raw | ConvertFrom-Json } else { $null }
}
function Write-Rt([string]$id, $obj) {
  $p = Join-Path $rtDir "$id.json"; $tmp = "$p.tmp"
  [IO.File]::WriteAllText($tmp, ($obj | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
  Move-Item -Force $tmp $p
}
function Get-Last($rt) { if ($rt -and $rt.attempts) { @($rt.attempts)[-1] } }
function Test-Alive($a) {
  if (-not $a -or $a.status -ne 'running' -or -not $a.pid) { return $false }
  $p = Get-Process -Id $a.pid -ErrorAction SilentlyContinue
  return [bool]($p -and [long]$p.StartTime.ToUniversalTime().Ticks -eq [long]$a.pidStart)   # pid reuse guard
}
function Test-Held($a) { $a -and $a.status -eq 'running' -and ($a.manual -or -not $a.pid -or (Test-Alive $a)) }
function Get-State($a) {   # process state as the protocol names it; 'dead' = running without a live process
  if ($a.status -eq 'running' -and -not $a.manual -and -not (Test-Alive $a)) { 'dead' } else { $a.status }
}

# Antigravity CLI asks "Do you trust this project?" for every new folder; trustedWorkspaces is an exact-path list.
# The launcher adds the worker folder before the start and removes it on cleanup; other keys and entries are kept.
function Set-AgyTrust([string]$dir, [bool]$add) {
  $p = if ($env:AGENTFLOW_AGY_SETTINGS) { $env:AGENTFLOW_AGY_SETTINGS } else { Join-Path $env:USERPROFILE '.gemini\antigravity-cli\settings.json' }
  if (-not $add -and -not (Test-Path $p)) { return }
  $json = if (Test-Path $p) { Get-Content $p -Raw -Encoding utf8 } else { '' }
  $node = [Text.Json.Nodes.JsonObject]::new()   # assigned directly: PowerShell would enumerate a node returned from an if
  if ("$json".Trim()) { $node = [Text.Json.Nodes.JsonNode]::Parse($json) }
  $list = $node['trustedWorkspaces']
  if ($null -eq $list) { if (-not $add) { return }; $list = [Text.Json.Nodes.JsonArray]::new(); $node['trustedWorkspaces'] = $list }
  $hits = @(for ($i = $list.Count - 1; $i -ge 0; $i--) { if ([string]$list[$i] -eq $dir) { $i } })   # -eq: case-insensitive
  if ($add -and $hits) { return }
  if (-not $add -and -not $hits) { return }
  if ($add) { $list.Add([Text.Json.Nodes.JsonValue]::Create($dir)) } else { foreach ($i in $hits) { $list.RemoveAt($i) } }
  $opt = [Text.Json.JsonSerializerOptions]@{ WriteIndented = $true; Encoder = [Text.Encodings.Web.JavaScriptEncoder]::UnsafeRelaxedJsonEscaping }
  New-Item -ItemType Directory -Force (Split-Path $p) | Out-Null
  $tmp = "$p.agentflow.tmp"
  [IO.File]::WriteAllText($tmp, $node.ToJsonString($opt), [Text.UTF8Encoding]::new($false))
  Move-Item -Force $tmp $p
}

# Copies the untracked files of a folder. A file git lists and we cannot copy stops everything: the folder is deleted next.
function Copy-Untracked([string]$dir, [string]$dest, [long]$max = 0) {   # returns the names of files over $max, not copied
  $files = @(git -C $dir -c core.quotepath=off ls-files --others --exclude-standard)
  if ($LASTEXITCODE) { throw "git ls-files failed in ${dir}: nothing removed" }
  foreach ($f in $files) {
    $src = Join-Path $dir $f.TrimEnd('/')
    $i = Get-Item -LiteralPath $src -Force -ErrorAction SilentlyContinue
    if (-not $i) { throw "cannot find '$f' that git lists in ${dir}: nothing removed" }
    if ($i.LinkType) { continue }   # a link from ## Setup: its target stays where it is
    if ($max -and -not $i.PSIsContainer -and $i.Length -gt $max) { $f; continue }
    $to = Join-Path $dest $f.TrimEnd('/'); New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null
    Copy-Item -LiteralPath $src $to -Recurse -Force -ErrorAction Stop
  }
}
function Save-Draft([string]$dir, [string]$dest) {   # uncommitted work of a folder -> patch and new files; returns $true when there was any
  if (-not (Test-Path $dir)) { return $false }
  $dirty = git -C $dir status --porcelain 2>$null; if ($LASTEXITCODE) { throw "git status failed in ${dir}: nothing removed" }
  if (-not $dirty) { return $false }
  New-Item -ItemType Directory -Force $dest | Out-Null
  # the options undo what the human's git config may do to a diff (another diff program, colours, prefixes)
  git -C $dir diff --no-ext-diff --no-textconv --no-color --no-relative --src-prefix=a/ --dst-prefix=b/ --binary "--output=$(Join-Path $dest 'changes.patch')" HEAD
  if ($LASTEXITCODE) { throw "could not save the changes of $dir as a patch (git diff exit $LASTEXITCODE): nothing removed" }
  Copy-Untracked $dir $dest | Out-Null
  $true
}
function Get-Ignored([string]$dir, $setup) {   # top names of git-ignored files, which no draft keeps
  $skip = @($setup | ForEach-Object { "$($_.path)".Replace('\', '/').Trim('/') }) + 'node_modules', '__pycache__', '.pytest_cache', '.venv'
  @(git -C $dir -c core.quotepath=off ls-files --others --ignored --exclude-standard --directory 2>$null | ForEach-Object { $_.TrimEnd('/') } | Where-Object { $_ -and $_ -notin $skip -and (Split-Path $_ -Leaf) -notin $skip })
}
function Remove-Links([string]$dir) {   # links from ## Setup or a package manager go first, at any depth, so that no deletion follows them out of the folder
  $todo = [Collections.Generic.Stack[string]]::new(); $todo.Push($dir)
  while ($todo.Count) {
    try { $subs = @([IO.DirectoryInfo]::new($todo.Pop()).EnumerateDirectories()) } catch { continue }
    foreach ($d in $subs) {
      if (($d.Attributes -band [IO.FileAttributes]::ReparsePoint) -and $d.LinkTarget) { [IO.Directory]::Delete($d.FullName, $false) }   # OneDrive folders are reparse points without a target
      else { $todo.Push($d.FullName) }
    }
  }
}
# A folder half removed (a locked file) has lost its .git and cannot say whose it is: the note in .runtime does.
function Get-RemovalNote([string]$id) { Join-Path $rtDir "$id.removing" }
function Test-HalfRemoved([string]$id, [string]$dir) {
  $n = Get-RemovalNote $id
  (Test-Path $dir) -and -not (Test-Path (Join-Path $dir '.git')) -and (Test-Path $n) -and (Get-Content $n -Raw -Encoding utf8).Trim() -eq $dir
}
function Remove-Folder([string]$id, [string]$dir) {   # a worktree or checkout whose work is saved
  if (Test-Path $dir) {
    $note = Get-RemovalNote $id
    [IO.File]::WriteAllText($note, $dir)
    Remove-Links $dir
    git -C $root worktree remove --force $dir 2>$null
    if (Test-Path $dir) {   # git may leave the folder and still report success
      try { Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction Stop }
      catch { Write-Warning "could not remove ${dir}: $($_.Exception.Message)" }
    }
    if (-not (Test-Path $dir)) { Remove-Item $note -ErrorAction SilentlyContinue }
  }
  git -C $root worktree prune
}
function Remove-Checkout($t) {   # tester checkouts are disposable; files the tester left there by mistake are kept
  if ($t.role -ne 'tester') { return }
  try { Set-AgyTrust $t.workdir $false } catch { Write-Warning "could not remove the Antigravity trust entry: $($_.Exception.Message)" }
  if (Test-Path $t.workdir) {
    if (Test-Path (Join-Path $t.workdir '.git')) {
      $keep = Join-Path $rtDir "$($t.id).evidence\checkout-leftovers-$(@((Read-Rt $t.id).attempts).Count)"
      $big = @(Copy-Untracked $t.workdir $keep 20MB)
      $say = @(if (Test-Path $keep) { "tester files saved from the checkout: $keep" }) + @(if ($big) { "over 20 MB, not saved: $($big -join ', ')" })
      if ($say) { $script:leftovers = $say -join '; ' }
    }
    Remove-Folder $t.id $t.workdir
  }
}
function Backup-Branch([string]$branch, [string]$main) {   # commits that are not on the main branch get a tag before the branch goes; returns the tag
  $sha = git -C $root rev-parse --verify --quiet "refs/heads/$branch"
  if (-not $sha) { return }
  git -C $root merge-base --is-ancestor $sha $main 2>$null
  if (-not $LASTEXITCODE) { return }
  $tag = "archive/$branch"; $n = 1
  while (($old = git -C $root rev-parse --verify --quiet "refs/tags/$tag") -and $old -ne $sha) { $n++; $tag = "archive/$branch-$n" }
  if (-not $old) { git -C $root tag $tag $sha; if ($LASTEXITCODE) { throw "could not tag $sha as ${tag}: branch $branch kept" } }
  $tag
}
function Clear-Task($t) {   # worktree and branch of a developer task; nothing is lost: drafts and unmerged commits are kept
  if (Test-Held (Get-Last (Read-Rt $t.id))) { throw "$($t.id) has a running attempt: -Stop it first" }
  $rt = Read-Rt $t.id
  foreach ($d in @($rt.attempts | ForEach-Object { $_.workdir } | Where-Object { $_ } | Select-Object -Unique)) { Set-AgyTrust $d $false }
  if ($t.role -ne 'developer') { return "$($t.id) cleanup: trust entries removed" }
  $say = @()
  if ((Test-Path $t.workdir) -and -not (Test-HalfRemoved $t.id $t.workdir)) {
    $cur = git -C $t.workdir rev-parse --abbrev-ref HEAD 2>$null
    if ($cur -ne $t.branch) { throw "folder $($t.workdir) is on branch '$cur', not on '$($t.branch)': not this task's, nothing removed" }
    $dest = Join-Path $rtDir "$($t.id).evidence\draft-$(Get-Date -Format yyyyMMdd-HHmmss)"
    if (Save-Draft $t.workdir $dest) { $say += "uncommitted changes saved to $dest" }
    $ign = Get-Ignored $t.workdir $t.setup
    if ($ign) { $say += "git-ignored files are not kept: $(@($ign | Select-Object -First 8) -join ', ')$(if ($ign.Count -gt 8) { " and $($ign.Count - 8) more" })" }
  }
  $tag = Backup-Branch $t.branch $t.mainBranch
  if ($tag) { $say += "unmerged commits kept under the tag $tag" }
  Remove-Folder $t.id $t.workdir
  if (Test-Path $t.workdir) { throw "$($t.id): $($t.workdir) is still there (in use?), branch kept; repeat -Cleanup" }
  if (git -C $root rev-parse --verify --quiet "refs/heads/$($t.branch)") { git -C $root branch -D $t.branch | Out-Null; if ($LASTEXITCODE) { throw "branch $($t.branch) not deleted" } }
  "$($t.id) cleanup: worktree and branch removed$(if ($say) { '; ' + ($say -join '; ') })"
}
function Initialize-Workdir($t) {   # worktree (developer) or disposable checkout (tester), then Setup links and copies
  if ($t.role -eq 'developer') {
    if (Test-HalfRemoved $t.id $t.workdir) { Remove-Folder $t.id $t.workdir }
    if (Test-Path $t.workdir) {
      $cur = git -C $t.workdir rev-parse --abbrev-ref HEAD 2>$null
      if ($cur -ne $t.branch) { throw "worktree $($t.workdir) is on branch '$cur', task needs '$($t.branch)'. Not this task's: stop." }
      $dest = Join-Path $rtDir "$($t.id).evidence\draft-$(Get-Date -Format yyyyMMdd-HHmmss)"
      if ($t.resume -like 'start fresh*' -and (Save-Draft $t.workdir $dest)) {
        git -C $t.workdir reset -q --hard HEAD; git -C $t.workdir clean -fdq
        Write-Host "worktree exists on $($t.branch): draft saved to $dest, folder reset to the last commit"
      } else { Write-Host "worktree exists on $($t.branch): resume" }
    } else {
      git -C $root worktree prune   # the folder may be gone while git still lists it
      $from = if ("$($t.resume)" -match '^`?([0-9a-fA-F]{7,40})\b') { $Matches[1] }
      if (git -C $root rev-parse --verify --quiet "refs/heads/$($t.branch)") {
        git -C $root worktree add $t.workdir $t.branch
        Write-Host "branch $($t.branch) exists: its last commit is the start"
      } elseif ($from) { git -C $root worktree add $t.workdir -b $t.branch $from; Write-Host "started from $from (Resume)" }
      else { git -C $root worktree add $t.workdir -b $t.branch }
      if ($LASTEXITCODE) { throw 'git worktree add failed' }
    }
  }
  if ($t.role -eq 'tester') {
    Remove-Checkout $t
    git -C $root worktree add --detach $t.workdir $t.sha
    if ($LASTEXITCODE) { throw 'git worktree add (tester checkout) failed' }
    New-Item -ItemType Directory -Force (Join-Path $rtDir "$($t.id).evidence") | Out-Null
  }
  foreach ($s in @($t.setup)) {
    $src = Join-Path $root $s.path; $dst = Join-Path $t.workdir $s.path
    if (Test-Path $dst) { continue }
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    if ($s.kind -eq 'link') { New-Item -ItemType Junction -Path $dst -Target $src | Out-Null }
    else { Copy-Item -Recurse $src $dst }
  }
}
function Get-WorkerEnv($t) {
  $e = [ordered]@{}
  foreach ($p in $t.env.PSObject.Properties) { $e[$p.Name] = $p.Value }
  $e['AGENTFLOW_TARGET'] = $t.target   # after the Task File env: production is never opted into by a task
  if ($t.role -eq 'tester') { $e['AGENTFLOW_EVIDENCE'] = Join-Path $rtDir "$($t.id).evidence" }
  # nothing in a worker window may wait for an answer: nobody reads it
  $e['GIT_TERMINAL_PROMPT'] = '0'; $e['GIT_ASK_YESNO'] = 'false'; $e['GCM_INTERACTIVE'] = 'never'
  $e['GIT_CONFIG_COUNT'] = '1'; $e['GIT_CONFIG_KEY_0'] = 'gc.auto'; $e['GIT_CONFIG_VALUE_0'] = '0'
  $e['CLAUDE_CODE_PROMPT_CACHE_TTL'] = '5m'   # a worker calls every few seconds; the 1-hour cache costs 2x to write instead of 1.25x (measured: less in all)
  return $e
}
function Complete-Attempt([string]$id, $rt, [string]$state) {   # end-of-attempt check, then the final state
  $a = Get-Last $rt
  Remove-Item (Get-McpFile $id) -Force -ErrorAction SilentlyContinue
  try {
    $bad = @((Invoke-Gate endcheck $id).violations)
    Remove-Checkout (Invoke-Gate task $id)
  } catch { $bad = @("end check failed: $($_.Exception.Message)") }
  if ($bad.Count) { $state = 'error' }
  $a.note = (@($a.note) + $bad + @($script:leftovers) | Where-Object { $_ }) -join '; '
  if ($a.log -and $a.exitCode -ne 0) {   # a run that ended well did not hit a limit, whatever its text says
    $l = Invoke-Gate limit $a.log @('--tool', $a.tool)
    $a.limitHit = $l.hit
    if ($l.hit) { $a | Add-Member -Force limitText $l.text; $a | Add-Member -Force limitResetAt $l.resetAt; $a | Add-Member -Force cause 'limit' }
  }
  $a.status = $state; $a.finishedAt = Now
  Write-Rt $id $rt
  Start-Stats
  if ($bad.Count) { Write-Warning "$id attempt $($a.n) failed the end check: $($bad -join '; ')" }
}

function Start-Stats {   # machine-wide statistics (AGENTFLOW_STATS): one collector reads the tools' own session files, in the background
  $app = if ($env:AGENTFLOW_STATS) { Join-Path $env:AGENTFLOW_STATS 'app\collect.py' }
  if ($app -and (Test-Path $app)) { try { Start-Process python -WindowStyle Hidden -ArgumentList "`"$app`"", '--project', "`"$root`"" } catch { Write-Warning "statistics: $($_.Exception.Message)" } }
}
function Get-LogAge($a) { if ($a.log -and (Test-Path $a.log)) { ((Get-Date) - (Get-Item $a.log).LastWriteTime).TotalMinutes } }   # minutes since the worker's last line

# End a running attempt: kill the process tree, then the end check. With a valid Outcome in the Result the
# worker has finished (an interactive tool keeps its window open): 'exited'. Without one: 'error' (hung worker).
function Stop-Attempt([string]$id, [string]$how) {
  $rt = Read-Rt $id; $a = Get-Last $rt
  if (Test-Alive $a) { taskkill /PID $a.pid /T /F | Out-Null }
  if (-not $a -or $a.status -ne 'running') { return }
  if ((Invoke-Gate result $id).class -ne 'none') { $a.note = "closed after Result ($how)"; Complete-Attempt $id $rt 'exited' }
  else { $a.exitCode = -1; $a.note = "stopped with $how"; Complete-Attempt $id $rt 'error' }
}
function Format-Finished([string]$id, [string]$state, $r, [string]$note) {   # the one line -Wait prints
  $s = "$id finished: attempt=$state result=$($r.class)"
  if ($r.roleValue) { $s += " $($r.roleField)=$($r.roleValue)" }
  if ($r.problem) { $s += " problem=`"$($r.problem)`"" }
  $a = Get-Last (Read-Rt $id)
  if ($a.limitHit) { $s += " limit$(if ($a.limitResetAt) { " resetsAt=$(Format-Utc $a.limitResetAt)" })" }
  $note = (@($note, $a.note) | Where-Object { $_ } | Select-Object -Unique) -join '; '
  if ($note) { $s += " note=`"$note`"" }
  $s + (Format-Context)
}
function Format-Context {   # the Orchestrator's own context, when Claude Code recorded it
  try { $c = Invoke-Gate context ''; if ($c.over) { " | your context: $([int]($c.tokens / 1000))k tokens, over $([int]($c.ceiling / 1000))k: Updating memory, Handoff, fresh session" } } catch {}
}

$quietMin = (Get-Content (Join-Path $flow 'tools\models.json') -Raw -Encoding utf8 | ConvertFrom-Json).quietMin

# --- -Status: process state of the last attempt of every task
if ($Status) {
  Get-ChildItem $rtDir -Filter 'T-*.json' | Where-Object { $_.Name -match '^T-\d+\.json$' } | Sort-Object Name | ForEach-Object {
    $rt = Get-Content $_.FullName -Raw | ConvertFrom-Json; $a = Get-Last $rt
    $res = try { (Invoke-Gate result $rt.taskId).class } catch { '?' }
    $mdl = if ($a.model -or $a.effort) { "  model=$(if ($a.model) { $a.model } else { 'default' })$(if ($a.effort) { "/$($a.effort)" })" } else { '' }
    $state = Get-State $a; $age = if ($state -eq 'running' -and $Tools[$a.tool].pipe) { Get-LogAge $a }
    $tail = $(if ($null -ne $age) { "  lastOutput=$([int]$age)min$(if ($age -ge $quietMin) { ' quiet' })" }) + $(if ($a.limitResetAt) { "  resetsAt=$(Format-Utc $a.limitResetAt)" }) + $(if ($a.note) { "  note=`"$($a.note)`"" })
    '{0}  {1,-8} attempt={2}  tool={3}{8}  exit={4}  limitHit={5}  result={6}  finished={7}{9}' -f $rt.taskId, $state, $a.n, $a.tool, $a.exitCode, $a.limitHit, $res, $(if ($a.finishedAt) { Format-Utc $a.finishedAt }), $mdl, $tail
  }
  return
}

# --- -Limits: the last usage-limit hit per tool, with the log line (it usually names the reset time)
if ($Limits) {
  $hits = @(Get-ChildItem $rtDir -Filter 'T-*.json' | Where-Object { $_.Name -match '^T-\d+\.json$' } | ForEach-Object {
      $o = Get-Content $_.FullName -Raw | ConvertFrom-Json
      foreach ($x in @($o.attempts)) { if ($x.limitHit) { [pscustomobject]@{ task = $o.taskId; a = $x } } } })
  foreach ($tool in $Tools.Keys | Sort-Object) {
    $last = $hits | Where-Object { $_.a.tool -eq $tool } | Sort-Object { [string]$_.a.finishedAt } | Select-Object -Last 1
    if ($last) { '{0,-7} last limit: {1} attempt {2}, finished {3}{5}: {4}' -f $tool, $last.task, $last.a.n, $(if ($last.a.finishedAt) { Format-Utc $last.a.finishedAt }), $(if ($last.a.limitText) { $last.a.limitText } else { '(no log line kept)' }), $(if ($last.a.limitResetAt) { ", resets $(Format-Utc $last.a.limitResetAt)" }) }
    else { '{0,-7} no limit hit recorded' -f $tool }
  }
  return
}

# --- -Wait: block until one task finishes, print one line, exit. No model, no network: the host tool runs it in
# the background (Claude Code run_in_background re-invokes the session on exit). Finished = the process ended,
# or (interactive tool, manual attempt) the Result has a valid Outcome unchanged for -GraceSec; an interactive
# window is then closed as 'exited' (a developer only with a clean worktree at its Change).
if ($Wait) {
  $ids = @(if ($TaskId) { $TaskId -split '[\s,;]+' | Where-Object { $_ } } else {
      Get-ChildItem $rtDir -Filter 'T-*.json' | Where-Object { $_.Name -match '^T-\d+\.json$' } | Sort-Object Name | ForEach-Object {
        $o = Get-Content $_.FullName -Raw | ConvertFrom-Json; if ((Get-Last $o).status -eq 'running') { $o.taskId } } })
  foreach ($id in $ids) { if ($id -notmatch '^T-\d+$') { throw "not a task id: $id" } }
  if (-not $ids) { Write-Output 'nothing to wait for'; exit 4 }
  $deadline = if ($TimeoutMin -gt 0) { (Get-Date).AddMinutes($TimeoutMin) }
  $seen = @{}   # id -> Result hash and when it last changed
  while ($true) {
    foreach ($id in $ids) {
      $a = Get-Last (Read-Rt $id); $state = if ($a) { Get-State $a } else { 'none' }
      $r = Invoke-Gate result $id
      if ($state -ne 'running') { Write-Output (Format-Finished $id $state $r ''); exit 0 }
      $byResult = $a.manual -or ($Tools[$a.tool] -and -not $Tools[$a.tool].pipe)   # pipe tools exit by themselves
      if ($r.class -eq 'none' -and $byResult) { continue }   # an interactive tool: its log does not show what it prints
      if ($r.class -eq 'none') {   # still working, or not any more: say so once, it is an observation and not a verdict
        $l = if ($a.log) { Invoke-Gate limit $a.log @('--tool', $a.tool) }
        if ($l.hit) {   # most tools end by themselves a moment later: then the finished line above is the better one
          if (-not $seen["$id limit"]) { $seen["$id limit"] = @{ at = Get-Date } }
          if (((Get-Date) - $seen["$id limit"].at).TotalSeconds -lt $GraceSec) { continue }
          Write-Output "$id limit: $($l.text) resetsAt=$(Format-Utc $l.resetAt); the process is still there: -Stop it, then Recovery 5"; exit 0
        }
        $age = Get-LogAge $a; $at = if ($null -ne $age) { (Get-Item $a.log).LastWriteTimeUtc.ToString('s') }
        if ($age -ge $quietMin -and $a.quietSeen -ne $at) {
          $rt = Read-Rt $id; (Get-Last $rt) | Add-Member -Force quietSeen $at; Write-Rt $id $rt
          Write-Output "$id quiet: no output for $([int]$age) min, no Result; look at the log tail: $($a.log)"; exit 0
        }
        continue
      }
      if (-not $byResult) {   # a tool that exits by itself did not, although its Result is written
        if (-not $seen[$id] -or $seen[$id].hash -ne $r.hash) { $seen[$id] = @{ hash = $r.hash; at = Get-Date }; continue }
        if (((Get-Date) - $seen[$id].at).TotalMinutes -lt $StuckMin) { continue }
        Write-Output "$id stuck: result=$($r.class) written $StuckMin min ago, the process does not exit; end it with -Stop (it counts as exited)"; exit 0
      }
      if (-not $seen[$id] -or $seen[$id].hash -ne $r.hash) { $seen[$id] = @{ hash = $r.hash; at = Get-Date }; continue }
      if (((Get-Date) - $seen[$id].at).TotalSeconds -lt $GraceSec) { continue }
      $note = ''
      if ($a.manual) { $note = 'manual attempt: end it with -MarkFinished' }
      else {
        $dirty = $a.role -eq 'developer' -and $r.class -eq 'completed' -and (
          (git -C $a.workdir status --porcelain 2>$null) -or -not "$(git -C $a.workdir rev-parse HEAD 2>$null)".StartsWith($r.roleValue))
        if ($dirty) { $note = 'window left open: worktree not clean at Change' }
        else { Stop-Attempt $id '-Wait'; $state = (Get-Last (Read-Rt $id)).status; $note = 'window closed after Result' }
      }
      Write-Output (Format-Finished $id $state $r $note); exit 0
    }
    if ($deadline -and (Get-Date) -gt $deadline) { Write-Output "timeout after $TimeoutMin min, still running: $($ids -join ', ')"; exit 3 }
    Start-Sleep -Seconds $PollSec
  }
}
if ($TaskId -notmatch '^T-\d+$') { throw 'TaskId T-NNN required' }

# --- -Stop: end a worker (or a manual attempt), release the lock
if ($Stop) {
  Stop-Attempt $TaskId '-Stop'
  $a = Get-Last (Read-Rt $TaskId)
  Write-Host "$TaskId stopped ($($a.status)), lock released"; return
}

# --- -Cleanup: the worktree and branch of a finished or abandoned task
if ($Cleanup) { Write-Host (Clear-Task (Invoke-Gate task $TaskId)); return }

# --- -Accept: verify -> merge -> ledger done -> full suite -> cleanup. Every step is skipped when it is already done, so a repeat goes on where it stopped.
if ($Accept) {
  $gate = Join-Path $flow 'tools\gate.py'; $led = Join-Path $flow 'tools\ledger.py'
  try { $hold = [IO.File]::Open((Join-Path $rtDir 'accept.lock'), 'OpenOrCreate', 'Write', 'None') }   # held open, so it is free even when this process dies
  catch { Write-Host "$TaskId not accepted: another -Accept is running, one merge at a time"; exit 1 }
  try {
    $t = Invoke-Gate task $TaskId
    $code = $t.role -eq 'developer'
    $suite = if (Test-Path (Join-Path $rtDir 'suite.json')) { Get-Content (Join-Path $rtDir 'suite.json') -Raw | ConvertFrom-Json }
    if ($code -and $suite.exit -and -not $Fix) { Write-Host "$TaskId not accepted: the full suite is red on $($t.mainBranch) since $(Format-Utc $suite.at) ($($suite.log)). Merge its fix first: -Accept -Fix"; exit 1 }
    if ($code -and (git -C $root rev-parse --verify --quiet MERGE_HEAD)) { Write-Host "$TaskId not accepted: a merge is open in the main folder. Finish it (git commit) or drop it (git merge --abort), then repeat"; exit 1 }
    $last = { if (Test-Path (Join-Path $rtDir "$TaskId.verify.json")) { @(Get-Content (Join-Path $rtDir "$TaskId.verify.json") -Raw | ConvertFrom-Json)[-1] } }
    if ($t.ledgerStatus -eq 'done') { $sha = & python $led show $TaskId --field commit }
    else {
      $rec = & $last
      $merged = $code -and $rec.ok -and $rec.sha -and "$(git -C $root rev-parse --verify --quiet "refs/heads/$($t.branch)")".StartsWith($rec.sha) -and $(git -C $root merge-base --is-ancestor $rec.sha $t.mainBranch 2>$null; -not $LASTEXITCODE)
      if (-not $merged) { & python $gate verify $TaskId; if ($LASTEXITCODE) { Write-Host "$TaskId not accepted: verify failed"; exit 1 } }   # merged by hand after a passing verify: nothing is left to compare
      $sha = (& $last).sha
      if ($t.ledgerStatus -notin 'in progress', 'review') { Write-Host "$TaskId not accepted: it is '$($t.ledgerStatus)' in the ledger, needs 'in progress' or 'review'"; exit 1 }
    }
    if ($code) {
      git -C $root merge-base --is-ancestor $sha $t.mainBranch 2>$null
      if ($LASTEXITCODE) {
        git -C $root merge --no-ff -m "Merge [$TaskId] $($t.title)" $sha
        if ($LASTEXITCODE) {
          if (git -C $root rev-parse --verify --quiet MERGE_HEAD) { git -C $root merge --abort }   # the merge this run opened
          Write-Host "$TaskId passed verify, but git could not merge it and nothing changed on $($t.mainBranch): merge by hand and commit, or make a fix task; then repeat -Accept"; exit 1
        }
      }
    }
    if ($t.ledgerStatus -ne 'done') {
      if ($t.ledgerStatus -eq 'in progress') { & python $led set $TaskId --status review | Out-Null; if ($LASTEXITCODE) { exit 1 } }
      & python $led set $TaskId --status done --commit $sha; if ($LASTEXITCODE) { exit 1 }
    }
    if (-not $code) { Write-Host (Clear-Task $t); return }
    $head = git -C $root rev-parse HEAD
    if (-not $suite -or $suite.exit -or $suite.sha -ne $head) {
      & python $gate suite; if ($LASTEXITCODE) { Write-Host "$TaskId is merged; the full suite is red: no more merges until a fix task is merged (-Accept -Fix)"; exit 1 }
    }
    Write-Host (Clear-Task $t); return
  } finally { $hold.Dispose() }   # the next -Accept can come from the same PowerShell session
}

# --- -MarkFinished: a manual attempt has finished (no process was observed: exit code stays empty)
if ($MarkFinished) {
  $rt = Read-Rt $TaskId; $a = Get-Last $rt
  if (-not $a -or -not $a.manual -or $a.status -ne 'running') { throw "$TaskId has no running manual attempt (start one with -Manual)" }
  Complete-Attempt $TaskId $rt 'exited'
  Write-Host "$TaskId manual attempt $($a.n): $($a.status)"; return
}

# --- -Worker: runs inside the visible window
if ($Worker) {
  $ErrorActionPreference = 'Continue'   # native stderr must not abort the worker
  $spec = $Tools[$Tool]
  $rt = Read-Rt $TaskId; $log = (Get-Last $rt).log
  $code = 1; $note = $null; $session = $null; $mcp = $null; $script:leftovers = $null
  try {
    # inside try: the window closes on exit, so a setup error must end up in the state file
    $t = Invoke-Gate task $TaskId @('--tool', $Tool)
    Set-Location -LiteralPath $t.workdir -ErrorAction Stop
    $e = Get-WorkerEnv $t
    foreach ($k in $e.Keys) { Set-Item "env:$k" $e[$k] }
    try { $Host.UI.RawUI.WindowTitle = "$TaskId $Tool $($t.role)" } catch {}
    $brief = Join-Path $rtDir "brief-$($t.role)-$Tool.md"
    $msg = & python (Join-Path $flow 'tools\gate.py') brief $t.role --tool $Tool --out $brief 2>&1; if ($LASTEXITCODE) { throw "brief: $msg" }
    if ($Tool -eq 'claude' -and @($t.launch.needs.mcp).Count) {   # may hold keys: outside the project, deleted below
      $mcp = Get-McpFile $TaskId
      $msg = & python (Join-Path $flow 'tools\gate.py') mcp $TaskId --tool claude --out $mcp 2>&1; if ($LASTEXITCODE) { throw "mcp config: $msg" }
    }
    $argv = @(& $spec.args $t $brief $mcp)
    if ($spec.pipe) {
      $in = if ($spec.stdin) { (Get-Content $brief -Raw -Encoding utf8) + "`n---`n`n" + $t.workerPrompt } else { '' }   # never the console: a tool must not wait for typing
      $w = [IO.StreamWriter]::new($log, $true, [Text.UTF8Encoding]::new($false)); $w.AutoFlush = $true
      try {
        $in | & $spec.exe @argv 2>&1 | ForEach-Object {
          $line = "$_"; $w.WriteLine($line)
          if (-not $session -and $line -match '"session_id":\s*"([0-9a-f-]{36})"|^session id: ([0-9a-f-]{36})') {
            $session = "$($Matches[1])$($Matches[2])"
            if ($mcp) { Remove-Item $mcp -Force -ErrorAction SilentlyContinue }   # the first event comes after the servers are started
          }
          if ($spec.json) { Format-Event $line } else { $line }
        } | Out-Host
      } finally { $w.Dispose() }
    } else {
      Start-Transcript -Path $log -Append | Out-Null
      & $spec.exe @argv
    }
    $code = $LASTEXITCODE
  } catch {
    $note = "launch error: $_"; Write-Host $note
  } finally {
    if (-not $spec.pipe) { try { Stop-Transcript | Out-Null } catch {} }
    if ($mcp) { Remove-Item $mcp -Force -ErrorAction SilentlyContinue }
  }
  Set-Location -LiteralPath $root   # leave the checkout so it can be removed
  $rt = Read-Rt $TaskId; $a = Get-Last $rt   # re-read: the launcher wrote the pid after start
  $a.exitCode = $code
  if ($session) { $a | Add-Member -Force session $session }   # links the attempt to the tool's own usage record
  if ($note) { $a.note = $note }
  Complete-Attempt $TaskId $rt $(if ($code -eq 0) { 'exited' } else { 'error' })
  Write-Host "`n$TaskId attempt $($a.n): $($a.status) (exit $code)."
  return   # no -NoExit: the window closes here
}

# --- launch (or -Manual): one global mutex from preflight until the state is written, so two launches never pass preflight together
function Get-Live { Get-ChildItem $rtDir -Filter 'T-*.json' | Where-Object { $_.Name -match '^T-\d+\.json$' } | ForEach-Object { $o = Get-Content $_.FullName -Raw | ConvertFrom-Json; if (Test-Held (Get-Last $o)) { $o.taskId } } }
function Format-Preflight($pf) { "$TaskId preflight failed, nothing was created:`n  - $($pf.problems -join "`n  - ")`nFix the Task File (or the project Preflight rules) and launch again." }
if (-not $Tool -and -not $Manual) { throw 'Tool required: codex | claude | agy (or -Manual)' }
$last = Get-Last (Read-Rt $TaskId)
if ($last -and $last.status -ne 'running' -and -not $last.cause -and -not $Cause) {   # without the reason no statistics can tell a weak model from a bad task
  throw "$TaskId attempt $($last.n) ($($last.status)) needs its cause before a new one: -Cause model | task-file | template | limit | environment | owner | defect"
}
if (-not $Manual) {   # before the lock: it can take a minute
  $pf = Invoke-Gate preflight $TaskId (@("--live=$((Get-Live) -join ',')", '--tool', $Tool))   # first: ## Checks that the project forbids must not run even once
  if (-not $pf.ok) { throw (Format-Preflight $pf) }
  $dry = Invoke-Gate dryrun $TaskId
  if ($dry.problems) { throw "$TaskId dry run of ## Checks failed, nothing was created:`n  - $($dry.problems -join "`n  - ")`nFix the command, or mark its line '(no dry-run)'." }
}
$lockPath = Join-Path $rtDir 'launch.lock'
try { $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'Write', 'None') }   # held by this process, so it is free when the process ends
catch { throw "another run-task.ps1 launch is in progress ($lockPath). Wait and check -Status." }
try {
  $rt = Read-Rt $TaskId; $prev = Get-Last $rt
  if (Test-Held $prev) {
    throw "$TaskId already has a running attempt ($($prev.tool), pid $($prev.pid)). One task = one worker. Stop it first: .agentflow\tools\run-task.ps1 $TaskId -Stop"
  }
  if ($prev -and $prev.status -eq 'running') {
    Write-Warning "previous attempt of $TaskId died without a final state (window closed?). Recovery applies."
    $prev.status = 'error'; $prev.note = 'dead: process gone without a final state'
    if (-not $Cause -and -not $prev.cause) { $prev | Add-Member -Force cause 'environment' }   # a closed window or a restart, not the model
    Remove-Item (Get-McpFile $TaskId) -Force -ErrorAction SilentlyContinue
  }
  if ($prev -and $Cause) { $prev | Add-Member -Force cause $Cause }
  $live = @(Get-Live)
  $pf = Invoke-Gate preflight $TaskId (@("--live=$($live -join ',')") + $(if ($Manual) { @('--manual') } else { @('--tool', $Tool) }))
  if (-not $pf.ok) { throw (Format-Preflight $pf) }
  $t = $pf.task
  if (-not $Manual -and $t.role -notin 'developer', 'tester') { throw "Role '$($t.role)': the launcher starts developer and tester only. Use -Manual." }
  Initialize-Workdir $t
  if ($Tool -eq 'agy') {
    try { Set-AgyTrust $t.workdir $true }
    catch { Write-Warning "Antigravity: could not add '$($t.workdir)' to its trusted folders ($($_.Exception.Message)); confirm the prompt in its window." }
  }

  if (-not $rt) { $rt = [pscustomobject]@{ taskId = $TaskId; attempts = @() } }
  $n = @($rt.attempts).Count + 1
  $a = [pscustomobject][ordered]@{ n = $n; tool = $(if ($Tool) { $Tool } else { 'manual' }); toolArgs = $(if ($Tool -eq 'codex') { (Get-CodexArgs $t.launch) -join ' ' })
    role = $t.role; manual = $Manual.IsPresent; status = 'running'; pid = $null; pidStart = $null; exitCode = $null
    startedAt = Now; finishedAt = $null; limitHit = $false; kind = $t.kind; tier = $t.launch.tier; cause = $null; model = $t.launch.model; effort = $t.launch.effort; target = $t.target; workdir = $t.workdir
    log = $(if ($Manual) { $null } else { Join-Path $rtDir "$TaskId.$n.log" }); baseline = (Invoke-Gate task $TaskId).baseline; note = $null }
  $rt.attempts = @($rt.attempts) + $a
  Write-Rt $TaskId $rt   # running attempt = lock for the worker's lifetime

  if ($Manual) {
    $e = Get-WorkerEnv $t
    Write-Host "$TaskId attempt $n ready for a manual start.`n  folder: $($t.workdir)`n  env:    $(@($e.Keys | ForEach-Object { "$_=$($e[$_])" }) -join ', ')`n  prompt: $($t.prompt)$(if ($t.modelSpec -or $t.effortSpec) { "`n  model:  Model: $($t.modelSpec) Effort: $($t.effortSpec) (start the tool with it)" })`nWhen it ends: .agentflow\tools\run-task.ps1 $TaskId -MarkFinished"
    return
  }
  $ps = if (Get-Command pwsh -ErrorAction SilentlyContinue) { 'pwsh' } else { 'powershell' }
  $style = if ($env:AGENTFLOW_WINDOW -in 'Normal', 'Hidden') { $env:AGENTFLOW_WINDOW } else { 'Minimized' }
  $p = Start-Process $ps -PassThru -WindowStyle $style -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass',
    '-File', "`"$PSCommandPath`"", $TaskId, $Tool, '-Worker'
  $rt = Read-Rt $TaskId; $cur = Get-Last $rt
  $wp = Get-Process -Id $p.Id -ErrorAction SilentlyContinue   # window closes on exit: may be gone already
  if ($cur.status -eq 'running' -and $wp) {   # worker may already have finished (e.g. tool not found)
    $cur.pid = $p.Id; $cur.pidStart = [long]$wp.StartTime.ToUniversalTime().Ticks
    Write-Rt $TaskId $rt
  }
} finally {
  $lock.Dispose()
}
Write-Host "$TaskId attempt $n started in $Tool$(if ($a.model -or $a.effort) { " (model $(if ($a.model) { $a.model } else { 'default' }), effort $(if ($a.effort) { $a.effort } else { 'default' }))" }) ($($style.ToLower()) window, pid $($p.Id)). log: $($a.log)"
