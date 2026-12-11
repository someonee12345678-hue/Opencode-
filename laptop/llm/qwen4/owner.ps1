# Dot-source this file to expose the local owner and shared switches.
$script:Qwen4ModeScript = Join-Path $PSScriptRoot '../../../phone/llm/qwen4/owner_mode.py'

function qwen4-owner {
    param(
        [Parameter(Mandatory, Position = 0)]
        [ValidateSet('on', 'off', 'status')] [string] $Action,
        [ValidateSet('UD-IQ1_S', 'UD-IQ2_XXS')] [string] $Quant = 'UD-IQ2_XXS',
        [switch] $FullModel
    )
    $options = @($Action, '--quant', $Quant)
    if ($FullModel) { $options += '--full-model' }
    & python.exe $script:Qwen4ModeScript @options
}

function qwen4-shared {
    param(
        [Parameter(Mandatory, Position = 0)]
        [ValidateSet('on', 'off', 'status')] [string] $Action,
        [ValidateSet('UD-IQ1_S', 'UD-IQ2_XXS')] [string] $Quant = 'UD-IQ2_XXS'
    )
    & python.exe $script:Qwen4ModeScript $Action --shared --quant $Quant
}
