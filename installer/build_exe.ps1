$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PayloadZip = Join-Path $PSScriptRoot "payload.zip"
$OutExe = Join-Path $RepoRoot "ComfyUI-Director-LazySetup.exe"
$CsFile = Join-Path $PSScriptRoot "LazyInstaller.cs"
$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

if (-not (Test-Path $Csc)) {
    throw "csc.exe not found at $Csc"
}

if (Test-Path $PayloadZip) { Remove-Item $PayloadZip -Force }

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$zip = [System.IO.Compression.ZipFile]::Open($PayloadZip, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($sub in @("custom_nodes", "workflows")) {
        $baseDir = Join-Path $RepoRoot $sub
        Get-ChildItem -Path $baseDir -Recurse -File | Where-Object {
            $_.FullName -notmatch '__pycache__|\.pyc$'
        } | ForEach-Object {
            $rel = $_.FullName.Substring($RepoRoot.Length + 1).Replace('\', '/')
            [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $zip,
                $_.FullName,
                $rel,
                [System.IO.Compression.CompressionLevel]::Optimal
            )
        }
    }
} finally {
    $zip.Dispose()
}

Write-Output ("Packed embedded payload: " + (Get-Item $PayloadZip).Length + " bytes")

& $Csc /nologo /codepage:65001 /target:winexe /optimize+ `
    /out:$OutExe `
    /r:System.dll `
    /r:System.Drawing.dll `
    /r:System.Windows.Forms.dll `
    /r:System.IO.Compression.dll `
    /r:System.IO.Compression.FileSystem.dll `
    /resource:"$PayloadZip,ComfyLazyPayload.zip" `
    $CsFile

if ($LASTEXITCODE -ne 0) {
    throw "csc.exe compilation failed with exit code $LASTEXITCODE"
}

Remove-Item $PayloadZip -Force -ErrorAction SilentlyContinue
Write-Output ("Built standalone EXE: " + $OutExe + " (" + (Get-Item $OutExe).Length + " bytes)")
