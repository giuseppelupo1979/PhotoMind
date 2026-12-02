import AppKit
import WebKit
import AVFoundation
import UniformTypeIdentifiers

final class Workspace: NSObject, WKURLSchemeHandler, WKScriptMessageHandlerWithReply, WKNavigationDelegate, WKUIDelegate {
    let resources: URL
    let engine: Engine
    var web: WKWebView!
    var pending = Set<ObjectIdentifier>()
    var dirty = false
    var recorder: AVAudioRecorder?
    var onQuit: (() -> Void)?

    init(resources: URL, engine: Engine, plus: Bool) throws {
        self.resources = resources; self.engine = engine
        super.init()
        let config = WKWebViewConfiguration()
        config.setURLSchemeHandler(self,forURLScheme:"photomind")
        let script = try String(contentsOf:resources.appendingPathComponent("Engine/desktop.js"), encoding:.utf8)
        let controller = config.userContentController
        controller.addScriptMessageHandler(self,contentWorld:.page,name:"desktop")
        controller.addUserScript(WKUserScript(source:"window.photomindPlus = " + (plus ? "true;" : "false;") + script,
                                               injectionTime:.atDocumentStart,forMainFrameOnly:true))
        web = WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate = self; web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = true
    }

    func close() {
        web.configuration.userContentController.removeScriptMessageHandler(forName:"desktop",contentWorld:.page)
        web.stopLoading()
        resetAudio()
    }

    func resetAudio() {
        if let rec = recorder { rec.stop(); try? FileManager.default.removeItem(at:rec.url) }
        recorder = nil
    }

    func page(_ path: String = "/") { web.load(URLRequest(url:URL(string:"photomind://app"+path)!)) }

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "app" else { task.didFailWithError(failure("Origine sconosciuta.")); return }
        let key = ObjectIdentifier(task); pending.insert(key)
        func finish(_ bytes: Data, _ type: String, _ code: Int = 200) {
            guard self.pending.remove(key) != nil else { return }
            let response = HTTPURLResponse(url:url,statusCode:code,httpVersion:nil,headerFields:[
                "Content-Type":type,"Content-Length":String(bytes.count),"Cache-Control":"no-store",
                "Content-Security-Policy":"default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; script-src 'self'; style-src 'self'; object-src 'none'; frame-src 'none'"])!
            task.didReceive(response); task.didReceive(bytes); task.didFinish()
        }
        let path = url.path
        if path.hasPrefix("/api/thumbnail/") || path.hasPrefix("/api/studio/media/") {
            engine.call(["op":"resource","path":path]) { result in
                switch result {
                case .success(let obj):
                    finish(Data(base64Encoded:obj["body"] as? String ?? "") ?? Data(),obj["type"] as? String ?? "application/octet-stream",obj["code"] as? Int ?? 500)
                case .failure(let e): finish(Data(e.localizedDescription.utf8),"text/plain",503)
                }
            }
            return
        }
        let file: String
        switch path {
        case "", "/": file = "index.html"
        case "/studio": file = "studio.html"
        case "/manuale-studio": file = "STUDIO.md"
        default:
            let parts = path.split(separator:"/")
            guard parts.count == 2, parts[0] == "assets", !parts[1].contains("..") else { finish(Data(),"text/plain",404); return }
            file = String(parts[1])
        }
        let types = ["html":"text/html; charset=utf-8","svg":"image/svg+xml","js":"text/javascript; charset=utf-8","css":"text/css; charset=utf-8","md":"text/plain; charset=utf-8"]
        let local = resources.appendingPathComponent("web").appendingPathComponent(file)
        guard let type = types[local.pathExtension], let bytes = try? Data(contentsOf:local) else { finish(Data(),"text/plain",404); return }
        finish(bytes,type)
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) { pending.remove(ObjectIdentifier(task)) }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
        guard let u = action.request.url, u.scheme == "photomind", u.host == "app" else { decisionHandler(.cancel); return }
        // Links, swipes, history, reloads and script navigations all leave the page: ask once for any of them.
        let leaves = action.targetFrame?.isMainFrame != false && (u.path != webView.url?.path || action.navigationType == .reload)
        if dirty, leaves {
            if !confirm("Uscire dallo Studio senza salvare le modifiche?") { decisionHandler(.cancel);return }
            dirty = false
        }
        if action.targetFrame == nil { webView.load(action.request); decisionHandler(.cancel) }
        else { decisionHandler(.allow) }
    }

    func confirm(_ question:String) -> Bool {
        let alert = NSAlert(); alert.messageText = question
        alert.addButton(withTitle:"Continua"); alert.addButton(withTitle:"Annulla")
        return alert.runModal() == .alertFirstButtonReturn
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message:String, initiatedByFrame frame:WKFrameInfo, completionHandler:@escaping(Bool)->Void) {
        completionHandler(confirm(message))
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?)->Void) {
        let p = NSOpenPanel(); p.allowsMultipleSelection = parameters.allowsMultipleSelection
        p.canChooseDirectories = parameters.allowsDirectories
        p.begin { completionHandler($0 == .OK ? p.urls : nil) }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?)->Void) {
        guard message.frameInfo.isMainFrame, message.frameInfo.request.url?.host == "app",
              message.frameInfo.request.url?.scheme == "photomind", let body = message.body as? Payload,
              let op = body["op"] as? String else { replyHandler(nil,"Richiesta sconosciuta."); return }
        switch op {
        case "dirty": dirty = body["value"] as? Bool ?? false; replyHandler([:],nil)
        case "resource","answer":
            engine.call(body) { result in
                switch result { case .success(let obj):replyHandler(obj,nil); case .failure(let e):replyHandler(nil,e.localizedDescription) }
            }
        case "folder":
            let panel = NSOpenPanel(); panel.canChooseDirectories = true; panel.canChooseFiles = false
            panel.prompt = "Usa questa cartella"
            panel.begin { replyHandler(["path":$0 == .OK ? panel.url?.path ?? "" : ""],nil) }
        case "save":
            guard let name = body["name"] as? String, let data = Data(base64Encoded:body["body"] as? String ?? "") else { replyHandler(nil,"File illeggibile."); return }
            let panel = NSSavePanel(); panel.nameFieldStringValue = URL(fileURLWithPath:name).lastPathComponent
            panel.begin { answer in
                do { if answer == .OK, let url = panel.url { try data.write(to:url,options:.atomic) }; replyHandler([:],nil) }
                catch { replyHandler(nil,error.localizedDescription) }
            }
        case "record":
            AVCaptureDevice.requestAccess(for:.audio) { ok in DispatchQueue.main.async {
                guard ok else { replyHandler(nil,"Consenti il microfono in Privacy e sicurezza oppure allega un audio.");return }
                do {
                    self.resetAudio()
                    let path = FileManager.default.temporaryDirectory.appendingPathComponent("PhotoMind-"+UUID().uuidString+".wav")
                    let rec = try AVAudioRecorder(url:path,settings:[AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,AVNumberOfChannelsKey:1,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false])
                    guard rec.record(forDuration:120) else {throw failure("Microfono non disponibile.")}
                    self.recorder = rec;replyHandler([:],nil)
                } catch { replyHandler(nil,error.localizedDescription) }
            }}
        case "endRecord":
            guard let rec = recorder else {replyHandler(nil,"Nessuna registrazione aperta.");return}
            rec.stop()
            defer { resetAudio() }
            do { replyHandler(["body":try Data(contentsOf:rec.url).base64EncodedString()],nil) } catch { replyHandler(nil,error.localizedDescription) }
        case "quit": replyHandler([:],nil); onQuit?()
        default: replyHandler(nil,"Azione non disponibile.")
        }
    }
}
