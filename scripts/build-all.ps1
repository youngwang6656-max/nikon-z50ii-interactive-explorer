param(
    [string]$ProjectRoot = (Join-Path $PSScriptRoot '..')
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
$blenderRunner = Join-Path $ProjectRoot 'scripts\run-blender.ps1'
$pnpmRunner = Join-Path $ProjectRoot 'scripts\pnpm.ps1'
$localBin = Join-Path $ProjectRoot 'node_modules\.bin'
$bundledNode = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin'

foreach ($required in @($blenderRunner, $pnpmRunner, $localBin, (Join-Path $bundledNode 'node.exe'))) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Required build dependency is missing: $required"
    }
}

function Invoke-BuildStep {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Script,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )
    Write-Output "[build-all] $Name"
    & $Script @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Build step '$Name' failed with exit code $LASTEXITCODE."
    }
}

$originalPath = $env:PATH
$env:PATH = "$bundledNode;$localBin;$originalPath"
Push-Location $ProjectRoot
try {
    Invoke-BuildStep 'Build Blender master scene' $blenderRunner @('--background', '--factory-startup', '--python', 'blender/build_master.py')
    Invoke-BuildStep 'Validate Blender scene' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/validate_scene.py')
    Invoke-BuildStep 'Assert internal geometry' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/tests/assert_internal_geometry.py')
    Invoke-BuildStep 'Assert removal motion' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/tests/assert_removal_motion.py')
    Invoke-BuildStep 'Render HDR environment' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/render_environment.py')
    # The master embeds the generated HDR so it also works outside this checkout.
    Invoke-BuildStep 'Pack the current HDR into the master' $blenderRunner @('--background', '--factory-startup', '--python', 'blender/build_master.py')
    Invoke-BuildStep 'Validate packed scene' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/validate_scene.py')
    foreach ($test in @(
        'access', 'castings', 'control_modules', 'electronics_detail', 'exterior_detail_contract', 'exterior_modules',
        'facade', 'finishing', 'flex_routes', 'internal_modules', 'lcd_hinge_geometry', 'metric_uv',
        'optical_fidelity', 'power_detail', 'rear_detail', 'shutter', 'solid_normals', 'builder_kernel',
        'internal_rebuild_idempotence', 'exterior_future_compatible', 'presentation', 'staging', 'framing'
    )) {
        Invoke-BuildStep "Assert $test" $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', "blender/tests/assert_$test.py")
    }
    foreach ($test in @('precision_lettering', 'build_save_guard', 'export_cleanup')) {
        Invoke-BuildStep "Assert $test" $blenderRunner @('--background', '--factory-startup', '--python', "blender/tests/assert_$test.py")
    }
    Invoke-BuildStep 'Render studio references' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/render_reference.py')
    Invoke-BuildStep 'Render macro references' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/render_details.py')
    Invoke-BuildStep 'Render orthographic views' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/render_orthographic.py')
    Invoke-BuildStep 'Check shading and exposure' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/tests/assert_materials_lighting.py')
    Invoke-BuildStep 'Export GLBs and manifest' $blenderRunner @('--background', 'artifacts/z50ii_master.blend', '--python', 'blender/export_modules.py')
    Invoke-BuildStep 'Assert Blender exports' $blenderRunner @('--background', '--factory-startup', '--python', 'blender/tests/assert_exports.py')
    Invoke-BuildStep 'Run unit tests' $pnpmRunner @('test')
    Invoke-BuildStep 'Build production viewer' $pnpmRunner @('build')
    Invoke-BuildStep 'Bundle standalone viewer' $pnpmRunner @('portable')
    Invoke-BuildStep 'Run Chrome and Edge acceptance tests' $pnpmRunner @('test:e2e')
    Write-Output '[build-all] All build and acceptance steps completed.'
}
finally {
    Pop-Location
    $env:PATH = $originalPath
}
