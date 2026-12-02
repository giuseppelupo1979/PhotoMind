import Foundation
import Darwin

typealias Payload = [String: Any]
typealias Reply = (Result<Payload, Error>) -> Void

func failure(_ message: String) -> NSError {
    NSError(domain: "PhotoMind", code: 1, userInfo: [NSLocalizedDescriptionKey: message])
}

final class Engine {
    let process = Process()
    private let input = Pipe(), output = Pipe()
    private let writer = DispatchQueue(label: "PhotoMind.write")
    private let reader = DispatchQueue(label: "PhotoMind.read")
    private var replies = [String: Reply]()
    var progress: ((String) -> Void)?
    var disconnected: (() -> Void)?

    init(resources: URL, profile: URL) throws {
        process.executableURL = resources.appendingPathComponent("python/bin/python3.13")
        process.arguments = ["-I", "-B", "-u", resources.appendingPathComponent("Engine/worker.py").path, profile.path]
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.standardError
        process.currentDirectoryURL = resources
        process.environment = ["PATH":"/usr/bin:/bin:/usr/sbin:/sbin","HOME":NSHomeDirectory(),"LANG":"en_US.UTF-8"]
        try process.run()
        reader.async { [weak self] in self?.readLoop() }
    }

    private func readLoop() {
        var pending = Data()
        while true {
            let chunk = output.fileHandleForReading.availableData
            if chunk.isEmpty { break }
            pending.append(chunk)
            while let end = pending.firstIndex(of: 10) {
                let line = Data(pending[..<end])
                pending.removeSubrange(...end)
                guard let object = (try? JSONSerialization.jsonObject(with: line)) as? Payload else { continue }
                DispatchQueue.main.async {
                    if let text = object["progress"] as? String { self.progress?(text) }
                    guard let key = object["id"] as? String, let callback = self.replies.removeValue(forKey:key) else { return }
                    if let value = object["result"] as? Payload { callback(.success(value)) }
                    else { callback(.failure(failure(object["error"] as? String ?? "Errore del motore."))) }
                }
            }
        }
        DispatchQueue.main.async {
            let callbacks = Array(self.replies.values)
            self.replies.removeAll()
            callbacks.forEach { $0(.failure(failure("Motore chiuso. Riapri PhotoMind."))) }
            self.disconnected?()
        }
    }

    func call(_ message: Payload, _ reply: @escaping Reply) {
        guard process.isRunning else { reply(.failure(failure("Il motore non è in esecuzione."))); return }
        let key = UUID().uuidString
        var item = message
        item["id"] = key
        do {
            var data = try JSONSerialization.data(withJSONObject:item)
            data.append(10)
            let frame = data
            replies[key] = reply
            writer.async {
                do { try self.input.fileHandleForWriting.write(contentsOf:frame) }
                catch { DispatchQueue.main.async { self.replies.removeValue(forKey:key)?(.failure(error)) } }
            }
        } catch { reply(.failure(error)) }
    }

    func stop() {
        if process.isRunning {
            let pid = process.processIdentifier
            if getpgid(pid) == pid { kill(-pid, SIGTERM) } else { process.terminate() }
        }
        try? input.fileHandleForWriting.close()
    }
}
