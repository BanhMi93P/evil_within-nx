# evil_within-nx: PowerShell build & codegen environment setup (0 bytes written to C:)
# Maps T: -> e:\!port\The Evil Within so paths have no spaces or '!' (required for devkitA64 -flto Makefiles).
# Redirects TEMP/TMP/caches into T:\temp\...
# Usage: . .\tools\env_init.ps1

$ErrorActionPreference = 'Stop'

$WorkDir = 'e:\!port\The Evil Within'
$Drive = 'T:'

if (-not (Test-Path "$Drive\")) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class TewDosDevice {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool DefineDosDeviceW(uint dwFlags, string lpDeviceName, string lpTargetPath);
}
"@
    if (-not [TewDosDevice]::DefineDosDeviceW(0, $Drive, $WorkDir)) {
        throw "DefineDosDeviceW failed for $Drive -> $WorkDir (err=$([Runtime.InteropServices.Marshal]::GetLastWin32Error()))"
    }
}

$TempRoot = "$Drive\temp"
foreach ($sub in @('tmp', 'pip', 'pycache', 'ccache')) {
    $p = Join-Path $TempRoot $sub
    if (-not (Test-Path $p)) { New-Item -ItemType Directory -Force -Path $p | Out-Null }
}

$env:TEMP = "$TempRoot\tmp"
$env:TMP = "$TempRoot\tmp"
$env:PIP_CACHE_DIR = "$TempRoot\pip"
$env:PYTHONPYCACHEPREFIX = "$TempRoot\pycache"
$env:CCACHE_DIR = "$TempRoot\ccache"

$VsRoot = 'D:\Visual Studio'
$MsvcVer = '14.44.35207'
$WinSdkRoot = 'C:\Program Files (x86)\Windows Kits\10'
$WinSdkVer = '10.0.26100.0'
$LlvmBin = 'C:\Program Files\LLVM\bin'
$PythonDir = 'C:\Users\Admin\AppData\Local\Programs\Python\Python311'

$MsvcDir = "$VsRoot\VC\Tools\MSVC\$MsvcVer"
$VsCMake = "$VsRoot\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin"
$VsNinja = "$VsRoot\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja"

$env:INCLUDE = @(
    "$MsvcDir\include",
    "$MsvcDir\ATLMFC\include",
    "$WinSdkRoot\Include\$WinSdkVer\ucrt",
    "$WinSdkRoot\Include\$WinSdkVer\um",
    "$WinSdkRoot\Include\$WinSdkVer\shared",
    "$WinSdkRoot\Include\$WinSdkVer\winrt",
    "$WinSdkRoot\Include\$WinSdkVer\cppwinrt"
) -join ';'

$env:LIB = @(
    "$MsvcDir\lib\x64",
    "$MsvcDir\ATLMFC\lib\x64",
    "$WinSdkRoot\Lib\$WinSdkVer\ucrt\x64",
    "$WinSdkRoot\Lib\$WinSdkVer\um\x64"
) -join ';'

$env:LIBPATH = "$MsvcDir\lib\x64"

$prepend = @($VsCMake, $VsNinja, $LlvmBin, $PythonDir, 'C:\Program Files\Git\cmd', "$MsvcDir\bin\Hostx64\x64")
$env:PATH = (($prepend -join ';') + ';' + $env:PATH)

$env:REXGLUE_DUMP_IMAGE = "$Drive\evil_within-nx\out\renut_image.bin"

$global:REX_CMAKE_COMPILERS = @(
    '-DCMAKE_C_COMPILER=C:/Program Files/LLVM/bin/clang.exe',
    '-DCMAKE_CXX_COMPILER=C:/Program Files/LLVM/bin/clang++.exe',
    '-DCMAKE_C_COMPILER_TARGET=x86_64-pc-windows-msvc',
    '-DCMAKE_CXX_COMPILER_TARGET=x86_64-pc-windows-msvc',
    '-DCMAKE_LINKER_TYPE=LLD',
    '-DCMAKE_RC_COMPILER=C:/Program Files/LLVM/bin/llvm-rc.exe',
    '-DCMAKE_AR=C:/Program Files/LLVM/bin/llvm-ar.exe',
    '-DCMAKE_C_FLAGS=-march=x86-64-v2',
    '-DCMAKE_CXX_FLAGS=-march=x86-64-v2',
    "-DPYTHON_EXECUTABLE=$PythonDir/python.exe",
    "-DPython3_EXECUTABLE=$PythonDir/python.exe"
)
