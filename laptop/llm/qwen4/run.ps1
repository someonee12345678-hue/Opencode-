# Runs in Windows PowerShell 5.1 or PowerShell 7, including via Invoke-Expression.
& {
    param([switch] $LoadFunctionsOnly, [switch] $OwnerChat)
    $ErrorActionPreference = 'Stop'
    $InformationPreference = 'Continue'
    $build = 'b13016'
    $revision = '9bf175881f7277a5721b020e78d42b0983b07cb1'
    $modelBase = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/$revision"
    $releaseBase = "https://github.com/ggml-org/llama.cpp/releases/download/$build"
    $archives = [ordered]@{
        CPU    = '7e207a3cc9308f053f217bbf8b4f073625cff47bc48a54e6cf1132afb2a892aa'
        Vulkan = '7d4874f7936fea638fa044c75ca19b9d70090c5ec58fce507069c9837922cf26'
        SYCL   = '1c3f12aceae7217e7c837f5fca221c3a2b7297e04b60fcc0e63b8b15aea70701'
    }
    $models = [ordered]@{
        'UD-IQ1_S' = @(
            @{ Bytes = 9752076384; Hash = '4356054864a5999aabbf931e13198f0c05bc3e9a65f95ab625caa412a2ce25ee' }
            @{ Bytes = 11520258240; Hash = '419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4' }
        )
        'UD-IQ2_XXS' = @(
            @{ Bytes = 11876524128; Hash = 'a3279790ac5ed52479275f9d7877f473f98261620541184d51a46d4414e2cc3b' }
            @{ Bytes = 11520258240; Hash = '419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4' }
        )
    }

    function Get-ShardName($Quant, $Number) {
        if ($Quant -eq 'AD-IQ2_XXS') {
            return "Qwen4-35B-A3B-Uncensored-$Quant-0000$Number-of-00002.gguf"
        }
        "$Quant/Qwen4-35B-A3B-$Quant-0000$Number-of-00002.gguf"
    }

    function Test-Download($Path, $Hash, [long] $Bytes) {
        $file = Get-Item -LiteralPath $Path -ErrorAction SilentlyContinue
        $null -ne $file -and ($Bytes -eq 0 -or $file.Length -eq $Bytes) -and
            (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -eq $Hash
    }

    function Get-RemainingSize($Path, $Pin) {
        if (Test-Download -Path $Path -Hash $Pin.Hash -Bytes $Pin.Bytes) { return 0 }
        $partial = Get-Item -LiteralPath "$Path.part" -ErrorAction SilentlyContinue
        if ($partial -and ($partial.Length -lt $Pin.Bytes -or
            (Test-Download -Path "$Path.part" -Hash $Pin.Hash -Bytes $Pin.Bytes))) {
            return $Pin.Bytes - $partial.Length
        }
        $Pin.Bytes
    }

    function Save-Download($Url, $Path, $Hash, [long] $Bytes = 0) {
        if (Test-Download -Path $Path -Hash $Hash -Bytes $Bytes) { return }
        $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Path)
        $partial = "$Path.part"
        if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
            Set-Variable -Name PSNativeCommandUseErrorActionPreference -Value $false -Scope Local
        }
        $name = Split-Path -Leaf $Path
        if (-not (Test-Download -Path $partial -Hash $Hash -Bytes $Bytes)) {
            $file = Get-Item -LiteralPath $partial -ErrorAction SilentlyContinue
            if ($file -and $Bytes -gt 0 -and $file.Length -ge $Bytes) {
                Remove-Item -LiteralPath $partial
            }
            Write-Information "Downloading $name"
            & $curl -q --fail --location --silent --connect-timeout 30 --speed-limit 1024 --speed-time 90 --continue-at - --output $partial $Url
            $downloadExit = $LASTEXITCODE
            if ($downloadExit -eq 33 -or $downloadExit -eq 36) {
                Remove-Item -LiteralPath $partial -ErrorAction SilentlyContinue
                & $curl -q --fail --location --silent --connect-timeout 30 --speed-limit 1024 --speed-time 90 --output $partial $Url
                $downloadExit = $LASTEXITCODE
            }
            if ($downloadExit -ne 0) { throw "Download stopped for $name (curl exit $downloadExit). Run again to resume." }
            if (-not (Test-Download -Path $partial -Hash $Hash -Bytes $Bytes)) {
                Remove-Item -LiteralPath $partial
                throw "Size or SHA-256 mismatch for $name. Run again to fetch a fresh copy."
            }
        }
        Move-Item -LiteralPath $partial -Destination $Path -Force
    }

    function Format-BenchSummary($Report) {
        function Format-BenchValue($Value) {
            if ($null -eq $Value) { return 'n/a' }
            if ($Value -is [double]) { return $Value.ToString('0.00', [Globalization.CultureInfo]::InvariantCulture) }
            $Value
        }

        "Laptop Qwen4 Stage 1 | llama.cpp $($Report.llama_build) | 128 prompt / 64 generated"
        if ($Report.disk_note) { $Report.disk_note }
        if (-not $Report.mtp_flag_available) { 'MTP flag unavailable in CPU llama-cli.' }
        ''
        'Quant | Backend | Threads | Mode | Status | Prompt tok/s | Gen tok/s | Peak MiB | Process read MB/tok | Engram'
        '--- | --- | --- | --- | --- | --- | --- | --- | --- | ---'
        foreach ($row in $Report.runs) {
            $peak = $null
            if ($null -ne $row.peak_rss_kib) { $peak = $row.peak_rss_kib / 1024 }
            $engram = if ($row.engram_on_storage) { 'file-backed' } else { 'unconfirmed' }
            $values = @($row.quant, $row.backend, $row.threads, $row.mode, $row.status, $row.prompt_tok_s,
                $row.generation_tok_s, $peak, $row.generation_process_read_mb_per_token, $engram)
            ($values | ForEach-Object { Format-BenchValue $_ }) -join ' | '
        }
        ''
        $Report.runs | ForEach-Object { $_.cpu_flags } | Sort-Object -Unique
        foreach ($row in $Report.runs) {
            if ($row.errors.Count) {
                "- $($row.quant) $($row.backend) t$($row.threads) $($row.mode): $($row.errors -join ' / ')"
            }
        }
    }

    function Format-IssueUrl([string[]] $Summary, [string] $Date) {
        $base = 'https://github.com/someonee12345678-hue/Opencode-/issues/new?title='
        $base += [uri]::EscapeDataString("Laptop Qwen4 bench $Date") + '&body='
        $body = ''
        $omitted = $false
        $suffix = [uri]::EscapeDataString("`nAdditional diagnostics are in the local summary.txt.")
        foreach ($line in $Summary) {
            # Escape one line at a time for Windows PowerShell's URI length limit.
            if ($line.Length -gt 5500) { $omitted = $true; continue }
            $encoded = [uri]::EscapeDataString("$line`n")
            if (($base.Length + $body.Length + $encoded.Length + $suffix.Length) -ge 6000) {
                $omitted = $true
                continue
            }
            $body += $encoded
        }
        if ($omitted) { $body += $suffix }
        $base + $body
    }

    function Initialize-ProcessReader {
        if ('Qwen4Bench.ProcessReader' -as [type]) { return }
        Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;

namespace Qwen4Bench {
    public sealed class ProcessReader {
        [StructLayout(LayoutKind.Sequential)]
        struct IoCounters {
            public ulong ReadOperations, WriteOperations, OtherOperations;
            public ulong ReadBytes, WriteBytes, OtherBytes;
        }

        [DllImport("kernel32.dll")]
        static extern bool GetProcessIoCounters(IntPtr process, out IoCounters counters);

        public string Output, Log;
        public int ExitCode;
        public bool TimedOut;
        public ulong? GenerationStart, GenerationEnd;
        public long PeakBytes;

        public static ProcessReader Run(string executable, string arguments, int timeout) {
            var result = new ProcessReader();
            var output = new StringBuilder();
            var log = new StringBuilder();
            using (var process = new Process()) {
                process.StartInfo = new ProcessStartInfo(executable, arguments) {
                    UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardInput = true, RedirectStandardOutput = true,
                    RedirectStandardError = true, WorkingDirectory = Path.GetDirectoryName(executable)
                };
                foreach (string name in Environment.GetEnvironmentVariables().Keys) {
                    if (name.StartsWith("LLAMA_ARG_", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("HF_TOKEN", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("GGML_BACKEND_PATH", StringComparison.OrdinalIgnoreCase))
                        process.StartInfo.EnvironmentVariables.Remove(name);
                }
                process.StartInfo.EnvironmentVariables["ONEAPI_DEVICE_SELECTOR"] = "level_zero:gpu";
                process.StartInfo.EnvironmentVariables["GGML_VK_VISIBLE_DEVICES"] = "0";
                process.StartInfo.EnvironmentVariables["LLAMA_LOG_COLORS"] = "0";
                IntPtr handle = IntPtr.Zero;
                process.OutputDataReceived += (sender, e) => {
                    if (e.Data == null) return;
                    if (Regex.IsMatch(e.Data, @"""n_gen""\s*:\s*64\b")) {
                        IoCounters io;
                        if (GetProcessIoCounters(handle, out io)) result.GenerationEnd = io.ReadBytes;
                    }
                    output.AppendLine(e.Data);
                };
                process.ErrorDataReceived += (sender, e) => {
                    if (e.Data == null) return;
                    if (e.Data.Contains("generation run 1/1")) {
                        IoCounters io;
                        if (GetProcessIoCounters(handle, out io)) result.GenerationStart = io.ReadBytes;
                    }
                    log.AppendLine(e.Data);
                };
                process.Start();
                try {
                    handle = process.Handle;
                    process.StandardInput.Close();
                    process.BeginOutputReadLine();
                    process.BeginErrorReadLine();
                    var clock = Stopwatch.StartNew();
                    while (!process.WaitForExit(100)) {
                        process.Refresh();
                        try { result.PeakBytes = Math.Max(result.PeakBytes, process.PeakWorkingSet64); }
                        catch (InvalidOperationException) { }
                        if (clock.ElapsedMilliseconds >= timeout) {
                            result.TimedOut = true;
                            break;
                        }
                    }
                } finally {
                    if (!process.HasExited) {
                        try { process.Kill(); }
                        catch (InvalidOperationException) { }
                    }
                    process.WaitForExit();
                }
                result.ExitCode = process.ExitCode;
            }
            result.Output = output.ToString();
            result.Log = log.ToString();
            return result;
        }
    }
}
'@
    }

    function Invoke-Llama($Exe, [string[]] $Arguments, [int] $Timeout = 600000) {
        # Windows filenames cannot contain quotes. All other benchmark arguments are fixed.
        $commandLine = ($Arguments | ForEach-Object { '"' + $_ + '"' }) -join ' '
        [Qwen4Bench.ProcessReader]::Run($Exe, $commandLine, $Timeout)
    }

    function Invoke-Benchmark($Exe, $Model, $Quant, $Backend, $Threads, [switch] $Mtp) {
        $row = [ordered]@{
            quant = $Quant; backend = $Backend; threads = $Threads; mode = 'baseline'; status = 'failed'
            prompt_tokens = $null; generated_tokens = $null; prompt_tok_s = $null; generation_tok_s = $null
            peak_rss_kib = $null; generation_read_mb_per_token = $null; io_first_observed_token = $null
            engram_on_storage = $null; engram_evidence = @(); hexagon_arch = @(); layer_offload = @()
            npu_access_error = $false; errors = @(); process_exit = $null
            draft_tokens = $null; draft_tokens_accepted = $null
            cpu_flags = @(); generation_process_read_mb_per_token = $null
        }
        $layers = '99'
        $device = if ($Backend -eq 'Vulkan') { 'Vulkan0' } else { 'SYCL0' }
        if ($Backend -eq 'CPU') { $layers = '0'; $device = 'none' }
        $options = @('-m', $Model, '-t', "$Threads", '-ngl', $layers, '--device', $device,
            '-b', '128', '-ub', '128', '--load-mode', 'mmap', '--lazy-mode', 'on', '--no-warmup')
        if ($Mtp) {
            $row.mode = 'MTP'
            $options += @('--offline', '--spec-type', 'draft-mtp', '--spec-draft-n-max', '2',
                '--single-turn', '--ignore-eos', '--show-timings', '--verbose', '--fit', 'off',
                '-c', '256', '-n', '64', '-p', (' hello' * 127))
        } else {
            $options += @('-p', '128', '-n', '64', '-r', '1', '-o', 'jsonl', '-v', '--progress')
        }
        Write-Information "Running $Quant $Backend t$Threads $($row.mode)"
        try {
            $run = Invoke-Llama -Exe $Exe -Arguments $options
            $row.process_exit = $run.ExitCode
            if ($run.PeakBytes -gt 0) { $row.peak_rss_kib = [long]($run.PeakBytes / 1024) }
            $log = $run.Log + "`n" + $run.Output
            $row.cpu_flags = @([regex]::Matches($log, '(?i)\b(?:AVX2|AVX512[A-Z0-9_]*|[A-Z0-9_]*VNNI)\s*=\s*[01]\b') |
                ForEach-Object { $_.Value } | Sort-Object -Unique)
            if ($log -match 'per_layer_token_embd[^\r\n]*lazy read enabled') {
                $row.engram_on_storage = $true
                $row.engram_evidence = @('per_layer_token_embd lazy read enabled')
            }
            $row.layer_offload = @([regex]::Matches($log, 'offloaded \d+/\d+ layers') |
                ForEach-Object { $_.Value } | Sort-Object -Unique)
            if ($run.TimedOut -or $run.ExitCode -ne 0) {
                # Publish known diagnostic phrases and the exit code without local paths or raw logs.
                $row.errors = @([regex]::Matches($log, '(?i)failed to (?:load model|run gen|run prompt|create context|allocate (?:a )?(?:[A-Z_]+ )?buffer)|invalid device|out of (?:device )?memory|VK_ERROR_[A-Z_]+|PI_ERROR_[A-Z_]+|ZE_RESULT_ERROR_[A-Z_]+|no (?:usable |compatible )?(?:gpu|devices?) found|unsupported model architecture') |
                    ForEach-Object { $_.Value } | Sort-Object -Unique)
                if ($run.TimedOut) { $row.errors += 'Benchmark timed out after 10 minutes.' }
                if ($run.ExitCode -eq -1073741515) { $row.errors += 'Windows could not find a required DLL.' }
                if ($run.ExitCode -eq -1073741701) { $row.errors += 'Windows rejected the executable or a required DLL.' }
                $row.errors += "llama.cpp exited with code $($run.ExitCode)."
                return $row
            }
            if ($Mtp) {
                if ($log -match 'Prompt:\s*([\d.]+) t/s \| Generation:\s*([\d.]+) t/s') {
                    $row.prompt_tok_s = [double]$Matches[1]
                    $row.generation_tok_s = [double]$Matches[2]
                }
                if ($log -match '(?i)statistics\s+draft-mtp:[^\r\n]*?#gen tokens\s*=\s*(\d+),\s*#acc tokens\s*=\s*(\d+)') {
                    $row.draft_tokens = [int]$Matches[1]
                    $row.draft_tokens_accepted = [int]$Matches[2]
                }
                $row.status = 'MTP unconfirmed'
                if ($row.draft_tokens -gt 0) { $row.status = 'MTP observed' }
                if ($null -eq $row.generation_tok_s) { $row.errors = @('llama-cli did not return completion timings.') }
            } else {
                foreach ($line in ($run.Output -split '\r?\n')) {
                    if ($line -notmatch '^\s*\{') { continue }
                    $sample = ConvertFrom-Json -InputObject $line
                    if ($sample.n_prompt -eq 128 -and $sample.n_gen -eq 0) {
                        $row.prompt_tokens = 128
                        $row.prompt_tok_s = [double]$sample.avg_ts
                    }
                    if ($sample.n_gen -eq 64 -and $sample.n_prompt -eq 0) {
                        $row.generated_tokens = 64
                        $row.generation_tok_s = [double]$sample.avg_ts
                    }
                }
                if ($row.prompt_tok_s -gt 0 -and $row.generation_tok_s -gt 0) {
                    $row.status = 'ok'
                    if ($Backend -ne 'CPU' -and -not ($row.layer_offload -match 'offloaded [1-9]\d*/')) {
                        $row.status = 'Offload unconfirmed'
                    }
                    if ($null -ne $run.GenerationStart -and $null -ne $run.GenerationEnd -and
                        $run.GenerationEnd -ge $run.GenerationStart) {
                        $row.generation_process_read_mb_per_token = ($run.GenerationEnd - $run.GenerationStart) / 64000000.0
                    }
                } else {
                    $row.errors = @('llama-bench did not return both expected timing rows.')
                }
            }
        } catch {
            $win32 = $_.Exception.InnerException
            while ($win32 -and $win32 -isnot [ComponentModel.Win32Exception]) { $win32 = $win32.InnerException }
            $row.errors = if ($win32) { @("Windows process error $($win32.NativeErrorCode): $([ComponentModel.Win32Exception]::new($win32.NativeErrorCode).Message)") }
                else { @("Benchmark could not run or its output could not be parsed ($($_.Exception.GetType().Name)).") }
        }
        $row
    }

    if ($LoadFunctionsOnly) {
        return @{ Summary = ${function:Format-BenchSummary}; IssueUrl = ${function:Format-IssueUrl}; Reader = ${function:Initialize-ProcessReader} }
    }

    if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem) {
        throw 'Run this benchmark in PowerShell on the Windows x64 laptop.'
    }
    if ($OwnerChat) {
        if (-not [Environment]::UserInteractive -or [Console]::IsInputRedirected -or [Console]::IsOutputRedirected) {
            throw 'Open a local interactive Windows PowerShell terminal for owner chat.'
        }
        if ((Read-Host 'Use a separate owner-only Windows account with no automation. Type OWNER to continue') -cne 'OWNER') {
            throw 'Owner chat cancelled.'
        }
        $revision = 'afbfb50e957f8cc5576c41ce0ccd4b51a249c10c'
        $modelBase = "https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF/resolve/$revision"
        $models = [ordered]@{
            'AD-IQ2_XXS' = @(
                @{ Bytes = 11619170592; Hash = '939428dc41eecfbc28140bf0890d91b1d0d8ef59f7c153491ec0048e85521fc8' }
                @{ Bytes = 11520258240; Hash = '49b857ad091ade192fedea77effbb613853803ec78cfef2a021d0502106ad089' }
            )
        }
        $archives = [ordered]@{ CPU = $archives.CPU }
    }
    $curl = (Get-Command curl.exe -CommandType Application).Source
    $root = Join-Path $env:USERPROFILE 'llm-qwen4'
    $null = New-Item -Path $root -ItemType Directory -Force
    $lock = [IO.File]::Open((Join-Path $root 'run.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    try {
        $modelRoot = if ($OwnerChat) { Join-Path $env:USERPROFILE 'llm-qwen4-owner' }
            else { Join-Path $root 'models' }
        $space = @{}
        foreach ($quant in $models.Keys) {
            $space[$quant] = 0L
            for ($i = 0; $i -lt 2; $i++) {
                $path = Join-Path $modelRoot (Get-ShardName $quant ($i + 1))
                $space[$quant] += Get-RemainingSize $path $models[$quant][$i]
            }
        }
        # Keep 20 decimal GB free, plus up to 2 GB for any archive downloads and expansion.
        $packageRoot = Join-Path $root $build
        $archiveReserve = 0L
        foreach ($backend in $archives.Keys) {
            if (-not (Test-Path -LiteralPath (Join-Path $packageRoot "$backend/.installed"))) { $archiveReserve = 2000000000L }
        }
        $free = ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($root))).AvailableFreeSpace
        $budget = $free - 20000000000L - $archiveReserve
        $quants = @($models.Keys)
        $note = ''
        if (-not $OwnerChat -and $budget -lt ($space[$quants[0]] + $space[$quants[1]])) {
            $note = 'Only UD-IQ1_S will run. Both quants would leave less than 20 GB free.'
            $quants = @($quants[0])
            Write-Information $note
        }
        if ($budget -lt $space[$quants[0]]) {
            throw "Free more disk space to install $($quants[0]) and leave 20 GB available."
        }

        $executables = @{}
        foreach ($backend in $archives.Keys) {
            $directory = Join-Path $packageRoot $backend
            $marker = Join-Path $directory '.installed'
            if (-not (Test-Path -LiteralPath $marker)) {
                $name = "llama-$build-bin-win-$($backend.ToLowerInvariant())-x64.zip"
                $zip = Join-Path $packageRoot $name
                Save-Download -Url "$releaseBase/$name" -Path $zip -Hash $archives[$backend]
                Write-Information "Extracting $backend"
                Expand-Archive -LiteralPath $zip -DestinationPath $directory -Force
                if (-not (Get-ChildItem -LiteralPath $directory -Filter llama-bench.exe -File -Recurse)) {
                    throw "llama-bench.exe was missing from the $backend archive."
                }
                Set-Content -LiteralPath $marker -Value $archives[$backend] -Encoding Ascii
            }
            $executables[$backend] = Get-ChildItem -LiteralPath $directory -Filter llama-bench.exe -File -Recurse |
                Select-Object -First 1 -ExpandProperty FullName
        }
        $cli = Join-Path (Split-Path -Parent $executables.CPU) 'llama-cli.exe'
        if ($OwnerChat -and -not (Test-Path -LiteralPath $cli -PathType Leaf)) {
            throw 'The CPU package is missing llama-cli.exe.'
        }
        foreach ($quant in $quants) {
            for ($i = 0; $i -lt 2; $i++) {
                $shard = Get-ShardName $quant ($i + 1)
                $pin = $models[$quant][$i]
                Save-Download -Url "$modelBase/$shard" -Path (Join-Path $modelRoot $shard) -Hash $pin.Hash -Bytes $pin.Bytes
            }
        }

        if ($OwnerChat) {
            $model = Join-Path $modelRoot (Get-ShardName $quants[0] 1)
            $savedEnvironment = Get-ChildItem Env: | Where-Object {
                $_.Name -like 'LLAMA_ARG_*' -or $_.Name -in @('HF_TOKEN', 'GGML_BACKEND_PATH')
            }
            try {
                foreach ($entry in $savedEnvironment) { Remove-Item -LiteralPath "Env:$($entry.Name)" }
                & $cli --offline --conversation --device none -ngl 0 -t 4 -c 1024 -b 32 -ub 32 -m $model `
                    --jinja --no-warmup --load-mode mmap --lazy-mode on `
                    --temp 0.35 --top-k 20 --top-p 0.9 --min-p 0 --repeat-penalty 1
                if ($LASTEXITCODE -ne 0) { throw "llama-cli exited with code $LASTEXITCODE." }
            } finally {
                foreach ($entry in $savedEnvironment) { Set-Item -LiteralPath "Env:$($entry.Name)" -Value $entry.Value }
            }
            return
        }

        Initialize-ProcessReader
        $supportsMtp = $false
        try {
            if (Test-Path -LiteralPath $cli) {
                $help = Invoke-Llama -Exe $cli -Arguments @('--help') -Timeout 30000
                $supportsMtp = ($help.Output + $help.Log) -match 'draft-mtp' -and
                    ($help.Output + $help.Log) -match '--single-turn'
            }
        } catch {
            Write-Information 'Could not probe CPU llama-cli for MTP.'
        }
        $report = [ordered]@{
            llama_build = $build; mtp_flag_available = $supportsMtp; runs = @()
            platform = 'Windows laptop'; model_revision = $revision; disk_note = $note
        }
        foreach ($quant in $quants) {
            $model = Join-Path $modelRoot (Get-ShardName $quant 1)
            $report.runs += Invoke-Benchmark -Exe $executables.CPU -Model $model -Quant $quant -Backend CPU -Threads 4
            $report.runs += Invoke-Benchmark -Exe $executables.CPU -Model $model -Quant $quant -Backend CPU -Threads 8
            $report.runs += Invoke-Benchmark -Exe $executables.Vulkan -Model $model -Quant $quant -Backend Vulkan -Threads 4
            $report.runs += Invoke-Benchmark -Exe $executables.SYCL -Model $model -Quant $quant -Backend SYCL -Threads 4
            if ($supportsMtp) {
                $report.runs += Invoke-Benchmark -Exe $cli -Model $model -Quant $quant -Backend CPU -Threads 4 -Mtp
            }
            $summary = @(Format-BenchSummary $report)
            $json = $report | ConvertTo-Json -Depth 8
            [IO.File]::WriteAllText((Join-Path $root 'results.json'), $json + "`n")
            [IO.File]::WriteAllLines((Join-Path $root 'summary.txt'), [string[]]$summary)
        }
        Write-Information 'Saved results.json and summary.txt in your llm-qwen4 folder.'
        $issue = Format-IssueUrl $summary (Get-Date -Format 'yyyy-MM-dd')
        Start-Process -FilePath $issue
        Write-Information 'Review the prefilled GitHub issue and tap Submit new issue.'
    } finally {
        $lock.Dispose()
    }
} @args
