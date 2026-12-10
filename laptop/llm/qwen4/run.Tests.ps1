BeforeAll {
    $runner = Join-Path $PSScriptRoot 'run.ps1'
    $script:helpers = & $runner -LoadFunctionsOnly
    $script:report = @{
        llama_build = 'b13016'
        mtp_flag_available = $false
        disk_note = 'Only UD-IQ1_S will run.'
        runs = @(
            @{
                quant = 'UD-IQ1_S'; backend = 'CPU'; threads = 4; mode = 'baseline'; status = 'ok'
                prompt_tok_s = 18.25; generation_tok_s = 2.5; peak_rss_kib = 1536
                generation_process_read_mb_per_token = 0.75; engram_on_storage = $true
                cpu_flags = @('AVX512 = 1', 'AVX512_VNNI = 1'); errors = @()
            }
            @{
                quant = 'UD-IQ1_S'; backend = 'Vulkan'; threads = 4; mode = 'baseline'; status = 'failed'
                errors = @('GPU & driver unavailable'); cpu_flags = @()
            }
        )
    }
}

Describe 'Laptop report' {
    It 'formats speeds, memory, unavailable values and failed backends' {
        $summary = (& $script:helpers.Summary $script:report) -join "`n"
        $summary | Should -Match '18\.25 \| 2\.50 \| 1\.50 \| 0\.75 \| file-backed'
        $summary | Should -Match 'failed \| n/a \| n/a \| n/a \| n/a \| unconfirmed'
        $summary | Should -Match 'Only UD-IQ1_S will run'
        $summary | Should -Match 'AVX512_VNNI = 1'
        $summary | Should -Match 'GPU & driver unavailable'
    }

    It 'encodes the issue title and report and bounds the URL even with long diagnostics' {
        $summary = @(& $script:helpers.Summary $script:report)
        $summary += ('&' * 10000)
        $summary += ('%' * 3000)
        $summary += ("Unicode check " + [char]0x03A9)
        $url = & $script:helpers.IssueUrl $summary '2026-12-10'
        $url.Length | Should -BeLessThan 6000
        $url | Should -Match '^https://github\.com/someonee12345678-hue/Opencode-/issues/new\?title=Laptop%20Qwen4%20bench%202026-12-10&body='
        $body = [uri]::UnescapeDataString(($url -split '&body=', 2)[1])
        $body | Should -Match '18\.25'
        $body | Should -Match 'GPU & driver unavailable'
        $body | Should -Match ("Unicode check " + [char]0x03A9)
        $body | Should -Match 'Additional diagnostics are in the local summary.txt'
    }

    It 'documents the raw main URL for this entry point' {
        $readme = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'README.md')
        $raw = 'https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/main/laptop/llm/qwen4/run.ps1'
        $readme | Should -Match ([regex]::Escape("irm $raw | iex"))
        Test-Path -LiteralPath $runner | Should -BeTrue
    }

    It 'compiles the Windows process reader' {
        & $script:helpers.Reader
        ('Qwen4Bench.ProcessReader' -as [type]) | Should -Not -BeNullOrEmpty
    }
}
