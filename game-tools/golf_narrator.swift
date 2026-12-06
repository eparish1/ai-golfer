import AVFoundation
import Foundation

// Use installed voices only. No sign-in, service requests, or changes to the
// system default. A voice must be both US English male and high quality.
func eligible(_ voice: AVSpeechSynthesisVoice) -> Bool {
    voice.language == "en-US" && voice.gender == .male && voice.quality != .default
}

func selectedVoice() -> AVSpeechSynthesisVoice? {
    AVSpeechSynthesisVoice.speechVoices().filter(eligible).sorted { a, b in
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
        diagnostic("Golf commentary: no Enhanced or Premium US English male voice installed. Captions only.")
        diagnostic("To enable speech, download a voice in System Settings > Accessibility > Read & Speak > System Voice > Manage Voices.")
        exit(1)
    }
    let tier = voice.quality == .enhanced ? "Enhanced" : "Premium"
    diagnostic("Golf commentary voice: \(voice.name) [\(tier), en-US].")
    print(voice.identifier)
} else if args.dropFirst().first == "speak" && args.count == 3 {
    guard args[2].utf8.count <= 125,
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
    let deadline = Date().addingTimeInterval(14)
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
