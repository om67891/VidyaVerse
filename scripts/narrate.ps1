$ErrorActionPreference="Stop"
Add-Type -AssemblyName System.Speech
$master=Get-Content -Raw -Encoding UTF8 "$PSScriptRoot\..\backend\content\history.json" | ConvertFrom-Json
$root="$PSScriptRoot\..\data\narration"
New-Item -ItemType Directory -Force -Path $root | Out-Null
$voice=New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice("Microsoft Zira Desktop")
$voice.Rate=-2
try {
 foreach ($chapter in $master.chapters) {
  foreach ($scene in $chapter.scenes) {
   $id=$scene.id
   if ($id -notmatch '^history_chapter_\d\d_s\d\d$') { throw "Invalid id" }
   $path="$root\$id"
   if ((Test-Path "$path.json") -and (Test-Path "$path.wav")) {continue}
   $voice.SetOutputToWaveFile("$path.tmp")
   $duration=0
   $marks=foreach($segment in $scene.caption_segments){
    $voice.Speak($segment.text)
    $bytes=(Get-Item "$path.tmp").Length
    $duration=[math]::Round(($bytes-46)/44.1)
    [int]$duration
   }
   $voice.SetOutputToNull()
   Move-Item -LiteralPath "$path.tmp" -Destination "$path.wav" -Force
   @{ends=@($marks);transcript=$scene.narration;voice=$voice.Voice.Name} | ConvertTo-Json | Set-Content -Encoding utf8 "$path.json"
  }
  Write-Output $chapter.id
 }
} finally {$voice.Dispose()}
