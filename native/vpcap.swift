// G1: microphone capture with Apple's voice processing (echo cancellation + noise suppression), 16 kHz mono int16 on stdout. Build: swiftc -O native/vpcap.swift -o native/vpcap (g1voice does this itself).
import AVFoundation
// Captures the microphone with Apple's voice-processing (echo cancellation + noise suppression) and writes 16 kHz mono int16 to stdout.
let useVP = CommandLine.arguments.contains("--vp")
let engine = AVAudioEngine()
let input = engine.inputNode
if useVP { do { try input.setVoiceProcessingEnabled(true) } catch { FileHandle.standardError.write("vp failed: \(error)\n".data(using: .utf8)!); exit(2) } }
if useVP, #available(macOS 14.0, *) { input.voiceProcessingOtherAudioDuckingConfiguration = AVAudioVoiceProcessingOtherAudioDuckingConfiguration(enableAdvancedDucking: false, duckingLevel: .min) }   // do not turn the robot's own voice down
let fmt = input.outputFormat(forBus: 0)
FileHandle.standardError.write("input format \(fmt.sampleRate) Hz, \(fmt.channelCount) ch, vp=\(useVP)\n".data(using: .utf8)!)
let out = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000, channels: 1, interleaved: true)!
let monoF = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: fmt.sampleRate, channels: 1, interleaved: false)!
let conv = AVAudioConverter(from: monoF, to: out)!
var dbg = 0
input.installTap(onBus: 0, bufferSize: 1024, format: fmt) { buf, _ in
    let n = Int(buf.frameLength); let ch = Int(buf.format.channelCount)
    guard let mb = AVAudioPCMBuffer(pcmFormat: monoF, frameCapacity: buf.frameLength), let src = buf.floatChannelData, let dst = mb.floatChannelData else { return }
    mb.frameLength = buf.frameLength
    var rms = [Float](repeating: 0, count: ch)
    for i in 0..<n { var m: Float = 0; for c in 0..<ch { let v = src[c][i]; m += v; rms[c] += v*v }; dst[0][i] = m / Float(ch) }
    let cap = AVAudioFrameCount(Double(n) * 16000.0 / fmt.sampleRate) + 16
    guard let ob = AVAudioPCMBuffer(pcmFormat: out, frameCapacity: cap) else { return }
    var given = false
    conv.convert(to: ob, error: nil) { _, st in if given { st.pointee = .noDataNow; return nil }; given = true; st.pointee = .haveData; return mb }
    let bytes = Int(ob.frameLength) * 2
    if bytes > 0, let p = ob.int16ChannelData { FileHandle.standardOutput.write(Data(bytes: p[0], count: bytes)) }
}
engine.prepare()
do { try engine.start() } catch { FileHandle.standardError.write("start failed: \(error)\n".data(using: .utf8)!); exit(3) }
RunLoop.main.run()
