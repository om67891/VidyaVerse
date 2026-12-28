# Synthesize friendly Indian-English (Microsoft Heera, en-IN) beat-timed WAV narration
# Uses Windows OneCore WinRT SpeechSynthesizer directly -> 16kHz 16-bit mono PCM WAV
# Concatenates caption beats with 320ms natural pauses and exact measured millisecond cue timings.
param(
    [string]$ContentRoot = "$PSScriptRoot\..\content\history",
    [string]$AudioOut = "$PSScriptRoot\..\data\narration",
    [string]$ChaptersFilter = "",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $AudioOut | Out-Null

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

[Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null

$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$heera = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -like '*Heera*' -and $_.Language -eq 'en-IN' } | Select-Object -First 1
if (-not $heera) { throw "Microsoft Heera (en-IN) voice not found on host." }
$synth.Voice = $heera
try { $synth.Options.SpeakingRate = 0.94 } catch {}

$sampleRate = 16000
$channels = 1
$bitsPerSample = 16
$bytesPerMs = ($sampleRate * $channels * ($bitsPerSample / 8)) / 1000.0
$pauseMs = 320
$pauseBytes = New-Object byte[] ([int]($pauseMs * $bytesPerMs))

function Write-WavFile([string]$Path, [byte[]]$PcmData) {
    $fs = [System.IO.File]::Create($Path)
    $bw = New-Object System.IO.BinaryWriter($fs)
    $dataLen = $PcmData.Length
    $bw.Write([System.Text.Encoding]::ASCII.GetBytes("RIFF"))
    $bw.Write([int](36 + $dataLen))
    $bw.Write([System.Text.Encoding]::ASCII.GetBytes("WAVE"))
    $bw.Write([System.Text.Encoding]::ASCII.GetBytes("fmt "))
    $bw.Write([int]16)
    $bw.Write([int16]1)
    $bw.Write([int16]$channels)
    $bw.Write([int]$sampleRate)
    $bw.Write([int]($sampleRate * $channels * ($bitsPerSample / 8)))
    $bw.Write([int16]($channels * ($bitsPerSample / 8)))
    $bw.Write([int16]$bitsPerSample)
    $bw.Write([System.Text.Encoding]::ASCII.GetBytes("data"))
    $bw.Write([int]$dataLen)
    $bw.Write($PcmData)
    $bw.Close(); $fs.Close()
}

function Synthesize-Pcm([string]$Text) {
    $stream = Await ($synth.SynthesizeTextToStreamAsync($Text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
    $reader = New-Object Windows.Storage.Streams.DataReader($stream)
    $null = Await ($reader.LoadAsync([uint32]$stream.Size)) ([uint32])
    $buf = New-Object byte[] $stream.Size
    $reader.ReadBytes($buf)
    $reader.Dispose(); $stream.Dispose()
    # Find 'data' chunk offset safely (WinRT outputs standard RIFF WAVE)
    $pos = 12
    while ($pos + 8 -le $buf.Length) {
        $tag = [System.Text.Encoding]::ASCII.GetString($buf, $pos, 4)
        $sz = [System.BitConverter]::ToInt32($buf, $pos + 4)
        if ($tag -eq "data") {
            $outLen = [Math]::Min($sz, $buf.Length - ($pos + 8))
            $pcm = New-Object byte[] $outLen
            [Array]::Copy($buf, $pos + 8, $pcm, 0, $outLen)
            return $pcm
        }
        $pos += 8 + $sz
    }
    throw "Invalid WAV stream from WinRT SpeechSynthesizer"
}

$manifest = Get-Content -Raw -Encoding UTF8 "$ContentRoot\manifest.json" | ConvertFrom-Json
$filterSet = @()
if ($ChaptersFilter) { $filterSet = $ChaptersFilter.Split(",") | ForEach-Object { $_.Trim() } }

$doneCount = 0
$skipCount = 0
try {
    foreach ($chEntry in $manifest.chapters) {
        $cid = $chEntry.chapter_id
        if ($filterSet.Count -gt 0 -and $cid -notin $filterSet) { continue }
        $chJson = Get-Content -Raw -Encoding UTF8 "$ContentRoot\chapters\$cid\chapter.json" | ConvertFrom-Json
        foreach ($sc in $chJson.scenes) {
            $sid = $sc.scene_id
            $wavPath = Join-Path $AudioOut "$sid.en.wav"
            $timingPath = Join-Path $AudioOut "$sid.en.timing.json"
            if (-not $Force -and (Test-Path $wavPath) -and (Test-Path $timingPath)) {
                $skipCount++
                continue
            }
            $msStream = New-Object System.IO.MemoryStream
            $cues = @()
            $cursorMs = 0
            $beatIdx = 0
            foreach ($beat in $sc.captions) {
                $beatPcm = Synthesize-Pcm $beat.text
                $beatDurMs = [int][Math]::Round($beatPcm.Length / $bytesPerMs)
                $startMs = $cursorMs
                $msStream.Write($beatPcm, 0, $beatPcm.Length)
                $endMs = $startMs + $beatDurMs
                $cues += [ordered]@{
                    beat_id = $beat.beat_id
                    start_ms = $startMs
                    end_ms = $endMs
                }
                $cursorMs = $endMs
                $beatIdx++
                if ($beatIdx -lt $sc.captions.Count) {
                    $msStream.Write($pauseBytes, 0, $pauseBytes.Length)
                    $cursorMs += $pauseMs
                }
            }
            $allPcm = $msStream.ToArray()
            $msStream.Dispose()
            Write-WavFile $wavPath $allPcm
            $totalDurMs = [int][Math]::Round($allPcm.Length / $bytesPerMs)
            $hash = (Get-FileHash -Path $wavPath -Algorithm SHA256).Hash.ToLower()
            $meta = [ordered]@{
                scene_id = $sid
                language = "en-IN"
                voice = $heera.DisplayName
                provider = "windows_winrt_onecore"
                rate = 0.94
                sample_rate = $sampleRate
                duration_ms = $totalDurMs
                checksum_sha256 = $hash
                transcript = $sc.narration_en
                timing_source = "measured_per_beat_pcm_concat"
                cues = $cues
                ends = @($cues | ForEach-Object { $_.end_ms })
            }
            $meta | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $timingPath
            $doneCount++
        }
        Write-Output "Narrated $cid (done=$doneCount, skipped=$skipCount)"
    }
} finally {
    $synth.Dispose()
}
Write-Output "COMPLETE: synthesized=$doneCount skipped=$skipCount"
