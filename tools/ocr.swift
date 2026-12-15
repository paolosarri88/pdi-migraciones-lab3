import Foundation
import Vision
let data = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["es", "en"]
request.usesLanguageCorrection = false
try VNImageRequestHandler(data: data, options: [:]).perform([request])
let lines = (request.results ?? []).compactMap { observation -> String? in
    guard let candidate = observation.topCandidates(1).first, candidate.confidence >= 0.4 else { return nil }
    return candidate.string
}
print(lines.joined(separator: "\n"))
