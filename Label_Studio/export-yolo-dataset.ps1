<# 
----- Script VS User Interface -----
Can we export our label studio labels/annotations with the YOLO format within the label studio user interface?
Yes — Project > Export > choose "YOLO with Images" > Export > downloads a zip via browser (into Windows Downloads folder).
Difference: UI export is one-click but manual (you'd still need to unzip + split train/val + write data.yaml yourself, and move the zip into ..\PythonProjects\datasets, the location that YOLO expects). The .\export-yolo-dataset.ps1 script does all of that automatically via the same API the UI button calls — same output, no manual steps, repeatable for every training round.
Use UI if: quick one-off check. Use script if: this repeats regularly (recommended for the class).
----------

Exports annotated data from Label Studio (YOLO format, with images),
splits into train/val, and writes a data.yaml ready for Ultralytics.

Puts everything under ..\PythonProjets\datasets\<DatasetName>\ on the host.

USAGE:
  .\export-yolo-dataset.ps1 -ProjectId 1                      # token is read from .env (written by start-label-studio.ps1)
  .\export-yolo-dataset.ps1 -ProjectId 1 -ApiToken "<token>"  # token given explicitly, .env is then ignored

ProjectID is the label studio labeling project id. If you started your first label studio project, the id=1
#>

param(
    [Parameter(Mandatory=$true)][int]$ProjectId,
    [string]$ApiToken = "",                            # empty = take LABEL_STUDIO_API_KEY from the .env next to this script
    [string]$LabelStudioUrl = "http://localhost:9089",   # matches ports: "9089:8080" in compose.yaml
    [string]$DatasetName = "dataset",
    [double]$TrainSplit = 0.8,
    [string]$ContainerMountPath = "/workspace/datasets"   # must match your -v target
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# 0. Resolve API token: -ApiToken wins, otherwise read it from .env next to this script
if ([string]::IsNullOrWhiteSpace($ApiToken)) {
    $EnvFile = Join-Path $PSScriptRoot ".env"
    if (Test-Path $EnvFile) {
        foreach ($line in Get-Content $EnvFile) {
            $t = $line.Trim()
            if ($t.StartsWith("#") -or -not $t.StartsWith("LABEL_STUDIO_API_KEY=")) { continue }
            $ApiToken = $t.Substring("LABEL_STUDIO_API_KEY=".Length).Trim().Trim('"', "'")
        }
    }
    if ([string]::IsNullOrWhiteSpace($ApiToken)) {
        Write-Host "ERROR: missing API token." -ForegroundColor Red
        Write-Host "  No -ApiToken given and no LABEL_STUDIO_API_KEY found in $EnvFile" -ForegroundColor Yellow
        Write-Host "  Fix: run .\start-label-studio.ps1 (it fetches the token and writes .env), or copy the token" -ForegroundColor Yellow
        Write-Host "  from Label Studio > Account & Settings > Access Token into .env as one line:" -ForegroundColor Yellow
        Write-Host "  LABEL_STUDIO_API_KEY=<your token>" -ForegroundColor Yellow
        Write-Host "  or pass it directly: .\export-yolo-dataset.ps1 -ProjectId $ProjectId -ApiToken <your token>" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "Using API token from .env" -ForegroundColor DarkGray
}

$DatasetsRoot = "..\PythonProjects\datasets"
$RawZip       = "$DatasetsRoot\_raw_export.zip"
$RawDir       = "$DatasetsRoot\_raw"
$OutDir       = "$DatasetsRoot\$DatasetName"

New-Item -ItemType Directory -Force -Path $DatasetsRoot | Out-Null
if (Test-Path $RawDir) { Remove-Item $RawDir -Recurse -Force }
if (Test-Path $OutDir) { Remove-Item $OutDir -Recurse -Force }

# 1. Export from Label Studio (YOLO + images bundled)
Write-Host "Exporting project $ProjectId from Label Studio..." -ForegroundColor Cyan
$Uri = "$LabelStudioUrl/api/projects/$ProjectId/export?exportType=YOLO_WITH_IMAGES&download_all_tasks=true"
Invoke-WebRequest -Uri $Uri -Headers @{ Authorization = "Token $ApiToken" } -OutFile $RawZip
# If this fails with 401: enable "Legacy Token" for your account in
# Organization > API Tokens Settings, and use that token instead.

# 2. Unzip
Write-Host "Unpacking..." -ForegroundColor Cyan
Expand-Archive -Path $RawZip -DestinationPath $RawDir -Force

# 3. Read class names and keep classes.txt with the exported dataset
#    @() is required: a one-class classes.txt is a single line, Get-Content then returns a plain
#    string, and $Classes[0] would yield the first LETTER ("P") instead of the whole line ("Papi").
$Classes = @(Get-Content "$RawDir\classes.txt" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith("#") })
if ($Classes.Count -eq 0) {
    Write-Host "ERROR: no classes found in $RawDir\classes.txt - label at least one object in project $ProjectId first." -ForegroundColor Red
    exit 1
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
Copy-Item "$RawDir\classes.txt" -Destination $OutDir -Force

# 4. Build train/val split
$Images = Get-ChildItem "$RawDir\images" -File | Sort-Object { Get-Random }
$SplitIndex = [Math]::Floor($Images.Count * $TrainSplit)
$TrainImgs = $Images[0..($SplitIndex - 1)]
$ValImgs   = $Images[$SplitIndex..($Images.Count - 1)]

foreach ($set in @(@{Name="train"; Files=$TrainImgs}, @{Name="val"; Files=$ValImgs})) {
    $imgOut = "$OutDir\images\$($set.Name)"
    $lblOut = "$OutDir\labels\$($set.Name)"
    New-Item -ItemType Directory -Force -Path $imgOut, $lblOut | Out-Null

    foreach ($img in $set.Files) {
        Copy-Item $img.FullName -Destination $imgOut
        $lblFile = "$RawDir\labels\$($img.BaseName).txt"
        if (Test-Path $lblFile) {
            Copy-Item $lblFile -Destination $lblOut
        }
    }
}

# 5. Write data.yaml (paths as seen INSIDE the training container)
$yaml = @"
path: $ContainerMountPath/$DatasetName
train: images/train
val: images/val
names:
"@
for ($i = 0; $i -lt $Classes.Count; $i++) {
    $yaml += "`n  $i`: $($Classes[$i])"
}
Set-Content -Path "$OutDir\data.yaml" -Value $yaml

# 6. Clean up
Remove-Item $RawZip, $RawDir -Recurse -Force

Write-Host "Done: $OutDir  ($($TrainImgs.Count) train / $($ValImgs.Count) val)" -ForegroundColor Green
Write-Host "In the training container, use: $ContainerMountPath/$DatasetName/data.yaml" -ForegroundColor Green
