BeforeAll {
    . "$PSScriptRoot/../install.ps1"
}
Describe 'Qwen4 plans' {
    It 'matches every shared plan and stop rule' {
        $cases = Get-Content "$PSScriptRoot/cases.json" -Raw | ConvertFrom-Json
        foreach ($case in $cases.PSObject.Properties) {
            $actual = Get-QwenPlan "$PSScriptRoot/fixtures/$($case.Name).json"
            foreach ($field in $case.Value.PSObject.Properties) {
                $actual.($field.Name) | Should -Be $field.Value -Because $case.Name
            }
        }
    }
}
