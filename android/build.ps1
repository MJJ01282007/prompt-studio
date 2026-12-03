$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

$SDK = 'D:\Android\sdk'
$BT  = Join-Path $SDK 'build-tools\34.0.0'
$AJAR = Join-Path $SDK 'platforms\android-34\android.jar'
$JAVAC = (Get-Command javac).Source
$KEYTOOL = Join-Path (Split-Path $JAVAC) 'keytool.exe'

foreach ($p in @($BT, $AJAR)) {
    if (-not (Test-Path $p)) { throw "missing: $p" }
}

$build = Join-Path $here 'build'
if (Test-Path $build) { Remove-Item $build -Recurse -Force }
New-Item -ItemType Directory -Path $build | Out-Null
New-Item -ItemType Directory -Path (Join-Path $build 'gen') | Out-Null
New-Item -ItemType Directory -Path (Join-Path $build 'classes') | Out-Null
New-Item -ItemType Directory -Path (Join-Path $build 'dex') | Out-Null

function Step($name, [scriptblock]$body) {
    Write-Host "==> $name" -ForegroundColor Cyan
    & $body
    if ($LASTEXITCODE -ne 0 -and $null -ne $LASTEXITCODE) { throw "$name failed (exit $LASTEXITCODE)" }
}

Step 'aapt2 compile' {
    & (Join-Path $BT 'aapt2.exe') compile --dir res -o (Join-Path $build 'res.zip')
}

Step 'aapt2 link' {
    & (Join-Path $BT 'aapt2.exe') link `
        -o (Join-Path $build 'base.apk') `
        -I $AJAR `
        --manifest AndroidManifest.xml `
        -R (Join-Path $build 'res.zip') `
        --java (Join-Path $build 'gen') `
        --min-sdk-version 21 `
        --target-sdk-version 34 `
        --version-code 1 --version-name 1.0
}

Write-Host "==> javac" -ForegroundColor Cyan
$srcs = @()
$srcs += (Join-Path $build 'gen\com\promptstudio\app\R.java')
$srcs += (Get-ChildItem -Path 'src' -Recurse -Filter *.java | ForEach-Object { $_.FullName })
$argFile = Join-Path $build 'javac.args'
($srcs | ForEach-Object { '"' + ($_ -replace '\\','\\') + '"' }) | Set-Content -Path $argFile -Encoding ASCII
& $JAVAC -encoding UTF-8 -source 8 -target 8 -nowarn `
    -bootclasspath $AJAR -classpath $AJAR `
    -d (Join-Path $build 'classes') "@$argFile" 2>&1 | Where-Object { $_ -notmatch 'bootstrap class path|source value 8|target value 8|deprecat' }
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

Step 'd8' {
    $classes = Get-ChildItem -Path (Join-Path $build 'classes') -Recurse -Filter *.class | ForEach-Object { $_.FullName }
    & (Join-Path $BT 'd8.bat') --release --min-api 21 --lib $AJAR `
        --output (Join-Path $build 'dex') $classes
}

Write-Host "==> pack dex" -ForegroundColor Cyan
$apk = Join-Path $build 'base.apk'
Push-Location (Join-Path $build 'dex')
& jar uf $apk classes.dex
Pop-Location
if ($LASTEXITCODE -ne 0) { throw "pack failed" }

Step 'zipalign' {
    & (Join-Path $BT 'zipalign.exe') -p -f 4 $apk (Join-Path $build 'aligned.apk')
}

$ks = Join-Path $here 'debug.keystore'
if (-not (Test-Path $ks)) {
    Write-Host "==> keytool (create debug keystore)" -ForegroundColor Cyan
    & $KEYTOOL -genkeypair -v -keystore $ks -storepass android -keypass android `
        -alias pwkey -keyalg RSA -keysize 2048 -validity 10950 `
        -dname "CN=prompt-studio, OU=prompt-studio, O=prompt-studio, L=Local, ST=Local, C=CN" | Out-Null
}

Step 'apksigner' {
    & (Join-Path $BT 'apksigner.bat') sign `
        --ks $ks --ks-pass pass:android --key-pass pass:android --ks-key-alias pwkey `
        --out (Join-Path $here 'prompt-studio.apk') (Join-Path $build 'aligned.apk')
}

Write-Host "==> verify" -ForegroundColor Cyan
& (Join-Path $BT 'apksigner.bat') verify --print-certs (Join-Path $here 'prompt-studio.apk')

$f = Get-Item (Join-Path $here 'prompt-studio.apk')
Write-Host ("BUILD OK -> {0}  {1:N1} MB" -f $f.FullName, ($f.Length/1MB)) -ForegroundColor Green
