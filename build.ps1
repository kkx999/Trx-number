$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$tag = (Get-Content VERSION -Raw).Trim()
if ($tag -notmatch '^v[0-9]+\.[0-9]+\.[0-9]+-beta\.[0-9]+$') { throw 'Invalid version' }
$root = Join-Path $PWD 'Trx-number'
$py = Join-Path $root runtime
$src = python -c 'import sys;print(sys.base_prefix)'
New-Item -Type Directory -Path "$py/Lib" -Force | Out-Null
Copy-Item "$src/python.exe","$src/python*.dll","$src/vcruntime*.dll","$src/LICENSE.txt","$src/DLLs","$src/tcl" -Destination $py -Recurse
Get-ChildItem "$src/Lib" -Exclude site-packages,test,idlelib,ensurepip,__pycache__ | Copy-Item -Destination "$py/Lib" -Recurse
@('Lib','DLLs','.', '..','../packages') | Set-Content "$py/python312._pth" -Encoding ascii
python -m pip install --target "$root/packages" --no-compile --only-binary=:all: --require-hashes -r windows.lock
Copy-Item *.py,kernels.cu,LICENSE,README.md,VERSION,windows.lock -Destination $root
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /platform:x64 /target:exe "/out:$root/Trx-number.exe" launcher.cs
Copy-Item "$root/Trx-number.exe" "$root/Trx-classic.exe"
& "$py/python.exe" -I -B -X utf8 "$root/compile_cuda.py"
if ($LASTEXITCODE -ne 0) { throw 'CUDA build failed' }
& "$root/Trx-number.exe" --test
if ($LASTEXITCODE -ne 0) { throw 'Portable runtime tests failed' }
$zip = "Trx-number-$tag-win64.zip"
Compress-Archive -Path $root -DestinationPath $zip -CompressionLevel Fastest
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
"$hash  $zip" | Set-Content SHA256SUMS.txt -Encoding ascii
