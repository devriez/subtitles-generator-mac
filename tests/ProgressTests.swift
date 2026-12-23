@main
enum ProgressTests {
    static func main() {
        let segment = "[00:59:58.000 --> 01:00:02.500] Hello"
        precondition(RecognitionProgress.segmentEnd(segment) == 3602.5)
        precondition(RecognitionProgress.segmentEnd("loading model") == nil)
        precondition(RecognitionProgress.segmentEnd("[00:00:00 --> 00:60:00]") == nil)
        precondition(RecognitionProgress(elapsed: 5, total: nil).fraction == nil)
        precondition(RecognitionProgress(elapsed: 5, total: 10).fraction == 0.5)
        precondition(RecognitionProgress(elapsed: 11, total: 10).fraction == 1)
    }
}
