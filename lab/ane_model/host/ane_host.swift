import Foundation
import CoreML

let path = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "out/ane_probe.mlmodelc"
let url = URL(fileURLWithPath: path)
let cfg = MLModelConfiguration()
cfg.computeUnits = .cpuAndNeuralEngine
do {
    let m = try MLModel(contentsOf: url, configuration: cfg)
    let a = try MLMultiArray(shape: [1, 16, 16], dataType: .float32)
    for i in 0..<a.count { a[i] = NSNumber(value: 1.0) }
    let p = try MLDictionaryFeatureProvider(dictionary: ["data": MLFeatureValue(multiArray: a)])
    let t0 = CFAbsoluteTimeGetCurrent()
    let out = try m.prediction(from: p)
    let dt = (CFAbsoluteTimeGetCurrent() - t0) * 1000.0
    print(String(format: "predict ok %.2f ms", dt))
    if let o = out.featureValue(for: "out")?.multiArrayValue {
        print("out", o.shape, o.count, o[0].floatValue)
    }
} catch {
    print("error: \(error)")
    exit(1)
}
