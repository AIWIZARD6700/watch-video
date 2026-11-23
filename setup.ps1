<#
Sets up watch-video on this Windows machine. Safe to run again.

  powershell -ExecutionPolicy Bypass -File setup.ps1 -Agent claude
  powershell -ExecutionPolicy Bypass -File setup.ps1 -Agent codex -Library "E:\Video Library" -LearningDir "C:\Notes\AI Learning"

-Agent        claude, codex, both or none: whose skill folder gets the watch-video skill.
-Library      where video folders are written. Default: D:\Video Library, or <home>\Video Library with no D: drive.
-LearningDir  where the learning workflow folders go. Left out: no learning folders are made.

What it changes: creates .venv here; installs Python 3.13 and ffmpeg with winget only if they are missing;
writes <agent home>\skills\watch-video (SKILL.md, with the paths of this folder's Python, watch_video.py and
make_brief.py filled in, BRIEF.md and MODEL-LEARNING.md; an existing file that differs is backed up beside it first);
creates folders under -LearningDir and never overwrites a file there.
#>
param(
    [ValidateSet('claude', 'codex', 'both', 'none')][string]$Agent = 'none',
    [string]$Library,
    [string]$LearningDir,
    [string]$ClaudeHome = (Join-Path $HOME '.claude'),
    [string]$CodexHome = (Join-Path $HOME '.codex')
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$utf8 = New-Object Text.UTF8Encoding $false

# The library is always passed to the tool explicitly, so a machine with no D: drive is not told to "move it to D:".
if ($Library) {
    if ($Library -match '"') { throw '-Library ends in a backslash before its closing quote, which Windows reads as part of the path. Remove that last backslash.' }
    $Library = [IO.Path]::GetFullPath($Library)
    if ($Library.Length -gt 3) { $Library = $Library.TrimEnd('\') }
} elseif (-not (Test-Path 'D:\')) { $Library = Join-Path $HOME 'Video Library' }
# Both paths are written into a quoted command line in the skill, where these two characters would be expanded.
if ("$root|$Library" -match '[$`]') { throw 'The tool folder and -Library cannot contain a dollar sign or a backtick. Move the folder or choose another library path.' }

function Say($m) { Write-Host "[setup] $m" }

function Test-Py($exe) {
    try { $v = & $exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null } catch { return $false }
    return ($LASTEXITCODE -eq 0 -and "$v".Trim() -eq '3.13')
}

function Find-Python {
    $list = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try { $p = & py -3.13 -c "import sys; print(sys.executable)" 2>$null; if ($LASTEXITCODE -eq 0 -and $p) { $list += "$p".Trim() } } catch {}
    }
    $c = Get-Command python -ErrorAction SilentlyContinue
    if ($c) { $list += $c.Source }
    $list += "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe", "$env:ProgramFiles\Python313\python.exe", 'C:\Python313\python.exe'
    foreach ($p in $list) { if ((Test-Path -LiteralPath $p) -and (Test-Py $p)) { return $p } }
    return $null
}

function Install-WithWinget($id, $name) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "$name is missing and winget is not available. Install $name by hand, then run setup again."
    }
    Say "installing $name with winget ($id)"
    winget install -e --id $id --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget could not install $name (exit code $LASTEXITCODE)." }
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

# 1. Python 3.13 (the pinned packages are proven on it) and ffmpeg
$py = Find-Python
if (-not $py) { Install-WithWinget 'Python.Python.3.13' 'Python 3.13'; $py = Find-Python }
if (-not $py) { throw 'Python 3.13 was installed but cannot be found. Open a new terminal and run setup again.' }
Say "Python: $py"

$restart = $false
if (-not ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue))) {
    Install-WithWinget 'Gyan.FFmpeg' 'ffmpeg'
    $restart = $true
    if (-not ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue))) { throw 'ffmpeg was installed but ffmpeg and ffprobe are not both on the PATH yet. Open a new terminal and run setup again.' }
}
Say "ffmpeg: $((Get-Command ffmpeg).Source)"

# 2. The tool's own Python environment
$vpy = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $vpy)) {
    Say 'creating .venv'
    & $py -m venv (Join-Path $root '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'could not create .venv' }
}
Say 'installing packages (the first run downloads about 1.5 GB)'
& $vpy -m pip install --disable-pip-version-check -q -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'pip install failed; the lines above say why' }
$gpus = & $vpy -c "import yt_dlp, faster_whisper, numpy, PIL, docx, ctranslate2; print(ctranslate2.get_cuda_device_count())"
if ($LASTEXITCODE -ne 0) { throw 'the packages installed but do not import' }
if ("$gpus".Trim() -eq '0') { Say 'no NVIDIA GPU found: transcription will run on the CPU (works, much slower)' } else { Say 'NVIDIA GPU found: transcription will use it' }

# 3. The skill, with this machine's paths filled in
$libraryArg = ''
if ($Library) { $libraryArg = ' --library "' + $Library + '"' }
$skill = [IO.File]::ReadAllText((Join-Path $root 'skill\SKILL.md'), $utf8)
$skill = $skill.Replace('{{PYTHON}}', $vpy).Replace('{{SCRIPT}}', (Join-Path $root 'watch_video.py')).Replace('{{LIBRARY_ARG}}', $libraryArg).Replace('{{BRIEF_SCRIPT}}', (Join-Path $root 'make_brief.py'))
$briefFile = Join-Path $root 'skill\BRIEF.md'
$brief = $null
if (Test-Path -LiteralPath $briefFile) { $brief = [IO.File]::ReadAllText($briefFile, $utf8) } else { Say 'skill\BRIEF.md is missing from this checkout, so BRIEF.md is not installed. Get a newer copy of the repository.' }
$modelLearningFile = Join-Path $root 'skill\MODEL-LEARNING.md'
$modelLearning = $null
if (Test-Path -LiteralPath $modelLearningFile) { $modelLearning = [IO.File]::ReadAllText($modelLearningFile, $utf8) } else { Say 'skill\MODEL-LEARNING.md is missing from this checkout, so MODEL-LEARNING.md is not installed. Get a newer copy of the repository.' }
$homes = @{ claude = $ClaudeHome; codex = $CodexHome }
$agents = @()
if ($Agent -eq 'both') { $agents = 'claude', 'codex' } elseif ($Agent -ne 'none') { $agents = , $Agent }
function Install-File($file, $text) {
    New-Item -ItemType Directory -Force ([IO.Path]::GetDirectoryName($file)) | Out-Null
    if ((Test-Path -LiteralPath $file) -and ([IO.File]::ReadAllText($file) -cne $text)) {
        $bak = "$file.bak-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        Copy-Item -LiteralPath $file $bak
        Say "an earlier file was kept as $bak"
    }
    [IO.File]::WriteAllText($file, $text, $utf8)
}
foreach ($a in $agents) {
    $skills = Join-Path $homes[$a] 'skills'
    Install-File (Join-Path $skills 'watch-video\SKILL.md') $skill
    if ($null -ne $brief) { Install-File (Join-Path $skills 'watch-video\BRIEF.md') $brief }
    if ($null -ne $modelLearning) { Install-File (Join-Path $skills 'watch-video\MODEL-LEARNING.md') $modelLearning }
    Say "skill written for ${a}: watch-video, in $skills"
}

# 4. The learning workflow folders (never overwrites)
if ($LearningDir) {
    New-Item -ItemType Directory -Force $LearningDir | Out-Null
    foreach ($f in 'AGENTS.md', 'CLAUDE.md', 'TEMPLATES.md') {
        $to = Join-Path $LearningDir $f
        if (-not (Test-Path -LiteralPath $to)) { Copy-Item -LiteralPath (Join-Path $root "learning\$f") $to }
    }
    $trees = @{ claude = 'Claude'; codex = 'Codex' }
    foreach ($a in $agents) {
        foreach ($d in '01 - Videos', '02 - Insights', '03 - Workflows', '04 - Skills', '05 - Sources', '06 - Decisions') {
            New-Item -ItemType Directory -Force (Join-Path $LearningDir "$($trees[$a])\$d") | Out-Null
        }
    }
    New-Item -ItemType Directory -Force (Join-Path $LearningDir 'Sessions') | Out-Null
    Say "learning folders ready: $LearningDir"
}

if ($Library) { Say "video library: $Library" } else { Say 'video library: D:\Video Library' }
if ($restart) {
    Say 'ffmpeg was just installed and this terminal cannot see it yet. Run this line first, then the tests:'
    Say "  `$env:Path = '$(Split-Path (Get-Command ffmpeg).Source)' + ';' + `$env:Path"
}
Say 'done. Next, run the tests in PowerShell (the first run downloads the 3 GB speech model):'
Say "  & `"$vpy`" `"$(Join-Path $root 'tests\test_watch_video.py')`""
Say "  & `"$vpy`" `"$(Join-Path $root 'tests\test_make_brief.py')`""
if ($restart) { Say 'Then restart your agent app so it can see ffmpeg.' }
if ($agents) { Say 'Restart your agent app so it loads the new skill.' }
