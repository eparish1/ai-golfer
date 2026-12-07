import AVFoundation
import Foundation

// Use installed English male voices only. Prefer the original US
// Enhanced/Premium options, then another higher-quality English voice,
// then a compact male voice. Never fall through to the system default.
func eligible(_ voice: AVSpeechSynthesisVoice) -> Bool {
    voice.language.hasPrefix("en-") && voice.gender == .male
}

func selectedVoice() -> AVSpeechSynthesisVoice? {
    func rank(_ voice: AVSpeechSynthesisVoice) -> Int {
        (voice.language == "en-US" ? 1 : 0) + (voice.quality == .default ? 0 : 2)
    }
    return AVSpeechSynthesisVoice.speechVoices().filter(eligible).sorted { a, b in
        if rank(a) != rank(b) { return rank(a) > rank(b) }
        if a.quality != b.quality { return a.quality.rawValue > b.quality.rawValue }
        return a.identifier < b.identifier
    }.first
}

func diagnostic(_ text: String) {
    FileHandle.standardError.write(Data((text + "\n").utf8))
}

final class SpeechStatus: NSObject, AVSpeechSynthesizerDelegate {
    var finished = false
    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer,
                           didFinish utterance: AVSpeechUtterance) { finished = true }
    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer,
                           didCancel utterance: AVSpeechUtterance) { finished = true }
}

let args = CommandLine.arguments
if args.dropFirst().first == "select" && args.count == 2 {
    guard let voice = selectedVoice() else {
        diagnostic("Golf commentary: no English male voice installed.")
        diagnostic("To enable speech, download a voice in System Settings > Accessibility > Read & Speak > System Voice > Manage Voices.")
        exit(1)
    }
    let tier = voice.quality == .default ? "Compact" : voice.quality == .enhanced ? "Enhanced" : "Premium"
    diagnostic("Golf commentary voice: \(voice.name) [\(tier), \(voice.language)].")
    print(voice.identifier)
} else if args.dropFirst().first == "speak" && args.count == 3 {
    guard args[2].utf8.count <= 1200,
          let id = ProcessInfo.processInfo.environment["AIGOLFER_NARRATOR_VOICE"],
          let voice = AVSpeechSynthesisVoice(identifier: id), eligible(voice) else {
        exit(1)
    }
    let synth = AVSpeechSynthesizer()
    let state = SpeechStatus()
    synth.delegate = state
    let utterance = AVSpeechUtterance(string: args[2])
    utterance.voice = voice
    utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.93
    synth.speak(utterance)
    let deadline = Date().addingTimeInterval(min(130, max(14, Double(args[2].utf8.count) / 9 + 5)))
    while !state.finished && Date() < deadline {
        RunLoop.current.run(until: Date().addingTimeInterval(0.06))
    }
    if !state.finished {
        synth.stopSpeaking(at: .immediate)
        exit(1)
    }
} else {
    exit(2)
}
