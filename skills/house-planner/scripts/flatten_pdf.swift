// Turns every page of a PDF into one grey 400 dpi image on A4 (macOS): prints the same from any viewer.
// swift flatten_pdf.swift in.pdf out.pdf
import Foundation
import CoreGraphics
let a = CommandLine.arguments, dpi: CGFloat = 400, k = dpi / 72
let d = CGPDFDocument(URL(fileURLWithPath: a[1]) as CFURL)!
var box = CGRect(x: 0, y: 0, width: 595.276, height: 841.89)
let out = CGContext(URL(fileURLWithPath: a[2]) as CFURL, mediaBox: &box, nil)!
for i in 1...d.numberOfPages {
  let p = d.page(at: i)!, w = Int(box.width * k), h = Int(box.height * k)
  let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                    space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
  c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: w, height: h)); c.scaleBy(x: k, y: k)
  c.drawPDFPage(p)
  out.beginPDFPage(nil); out.draw(c.makeImage()!, in: box); out.endPDFPage()
}
out.closePDF()
