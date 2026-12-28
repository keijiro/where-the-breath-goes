import AppKit

// Bake only the printed characters and credit lines. The same film can
// then play on machines without the Japanese fonts used to set the type.
let folder = URL(fileURLWithPath: "Assets/Film")
let lyrics = try String(contentsOf: folder.appendingPathComponent("Lyrics.txt"), encoding: .utf8)
let glyphs = Set(lyrics.filter { $0.isLetter } + "息のゆくえ四国めたん").sorted()
precondition(glyphs.count <= 96)

let side = 2048
let ctx = CGContext(data: nil, width: side, height: side, bitsPerComponent: 8, bytesPerRow: side,
                    space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
ctx.setFillColor(gray: 0, alpha: 1)
ctx.fill(CGRect(x: 0, y: 0, width: side, height: side))
ctx.setFillColor(gray: 1, alpha: 1)

func printLine(_ text: String, _ font: String, _ size: CGFloat, _ kern: CGFloat,
               _ x: CGFloat, _ y: CGFloat, _ width: CGFloat) {
    let attributes: [NSAttributedString.Key: Any] = [
        .font: NSFont(name: font, size: size)!, .kern: kern, .foregroundColor: NSColor.white
    ]
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: attributes))
    let bounds = CTLineGetBoundsWithOptions(line, [.useGlyphPathBounds])
    precondition(bounds.width < width && bounds.height < 128, text)
    ctx.textPosition = CGPoint(x: x - bounds.midX, y: 2048 - y - bounds.midY)
    CTLineDraw(line, ctx)
}

for (index, c) in glyphs.enumerated() {
    printLine(String(c), "HiraMinProN-W3", 98, 0, CGFloat(index % 16 * 128 + 64),
              CGFloat(index / 16 * 128 + 64), 128)
}

printLine("Where the Breath Goes", "Baskerville-Italic", 78, 6, 1024, 832, 1024)
printLine("V O C A L", "Baskerville", 52, 9, 1024, 960, 512)
printLine("VOICEVOX:四国めたん", "HiraMinProN-W3", 80, 6, 1024, 1088, 1024)
printLine("Composed & Produced by", "Baskerville-Italic", 64, 4, 1024, 1216, 1024)
printLine("Claude Opus 5.6", "Baskerville", 84, 8, 1024, 1344, 1024)

// Larger masters keep the hairlines of the opening title intact.
for (index, c) in "息のゆくえ".enumerated() {
    let font = NSFont(name: "HiraMinProN-W3", size: 210)!
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: String(c),
                         attributes: [.font:font, .foregroundColor:NSColor.white]))
    let box = CTLineGetBoundsWithOptions(line, [.useGlyphPathBounds])
    ctx.textPosition = CGPoint(x: CGFloat(index * 256 + 128) - box.midX, y: 512 - box.midY)
    CTLineDraw(line, ctx)
}
// A small printer's ornament for the spaces between lines.
ctx.setStrokeColor(gray: 1, alpha: 1)
ctx.setLineCap(.round)
ctx.setLineWidth(4)
ctx.saveGState()
ctx.translateBy(x: 1024, y: 192)
for side: CGFloat in [-1, 1] {
    ctx.move(to: CGPoint(x: side * 117, y: 0))
    ctx.addLine(to: CGPoint(x: side * 422, y: 0))
    ctx.strokePath()
    for x: CGFloat in [116, 422, 452] {
        ctx.fillEllipse(in: CGRect(x: side*x - 6, y: -6, width: 12, height: 12))
    }
}
for _ in 0..<6 {
    ctx.move(to: .zero)
    ctx.addLine(to: CGPoint(x: 0, y: 87))
    for side: CGFloat in [-1, 1] {
        ctx.move(to: CGPoint(x: 0, y: 45))
        ctx.addLine(to: CGPoint(x: side * 19, y: 64))
        ctx.move(to: CGPoint(x: 0, y: 18))
        ctx.addLine(to: CGPoint(x: side * 19, y: 33))
    }
    ctx.strokePath()
    ctx.fillEllipse(in: CGRect(x: -6, y: 80, width: 12, height: 12))
    ctx.rotate(by: .pi / 3)
}
ctx.restoreGState()
let file = NSBitmapImageRep(cgImage: ctx.makeImage()!)
try file.representation(using: .png, properties: [:])!.write(to: folder.appendingPathComponent("Lettering.png"))
try String(glyphs).write(to: folder.appendingPathComponent("Alphabet.txt"), atomically: true, encoding: .utf8)
