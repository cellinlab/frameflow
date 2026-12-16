// Read 512 x 288 RGBA samples on stdin. Emit one JSON list per frame, no identity data.
import CoreGraphics
import Foundation
import Vision

let width = 512, height = 288
let bytes = width * height * 4
let input = FileHandle.standardInput
while let data = try input.read(upToCount: bytes), !data.isEmpty {
    var buffer = data
    while buffer.count < bytes {
        guard let rest = try input.read(upToCount: bytes - buffer.count), !rest.isEmpty else {
            throw CocoaError(.fileReadCorruptFile)
        }
        buffer.append(rest)
    }
    try autoreleasepool {
        guard let provider = CGDataProvider(data: buffer as CFData),
              let image = CGImage(
                width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32,
                bytesPerRow: width * 4, space: CGColorSpaceCreateDeviceRGB(),
                bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue),
                provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent
              ) else { throw CocoaError(.fileReadCorruptFile) }
        let request = VNDetectFaceRectanglesRequest()
        try VNImageRequestHandler(cgImage: image).perform([request])
        let boxes = (request.results ?? []).map {
            [$0.boundingBox.midX, $0.boundingBox.width, CGFloat($0.confidence)]
        }
        var output = try JSONSerialization.data(withJSONObject: boxes)
        output.append(10)
        FileHandle.standardOutput.write(output)
    }
}
