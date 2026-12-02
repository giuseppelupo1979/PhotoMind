import AppKit
import WebKit

final class WindowCheck {
    let app: Application
    let disk=ProcessInfo.processInfo.environment["QA_DISK"]!
    let out=URL(fileURLWithPath:ProcessInfo.processInfo.environment["QA_OUTPUT"]!)
    let tier=ProcessInfo.processInfo.environment["QA_TIER"]!
    var step=0, polling=false, finished=false
    var started=Date()
    var timer: Timer?
    init(_ app:Application){self.app=app}
    func start(){timer=Timer.scheduledTimer(withTimeInterval:0.22,repeats:true){_ in self.tick()}}
    func fail(_ text:String){
        guard !finished else{return};finished=true
        FileHandle.standardError.write(Data(("UI: "+text+" step "+String(step)+"\n").utf8))
        app.engine?.stop();exit(1)
    }
    func save(_ img:NSImage,_ name:String) {
        if let tiff=img.tiffRepresentation,let rep=NSBitmapImageRep(data:tiff),let png=rep.representation(using:.png,properties:[:]){
            try? png.write(to:out.appendingPathComponent(name+".png"))
        }
    }
    func js(_ code:String,_ callback:@escaping(Any?)->Void) {
        polling=true
        app.workspace!.web.evaluateJavaScript(code){result,error in
            self.polling=false
            if let error=error{self.fail(error.localizedDescription);return}
            callback(result)
        }
    }
    func tick(){
        guard !finished,!polling else{return}
        if Date().timeIntervalSince(started)>175{fail(app.status.stringValue);return}
        switch step {
        case 0:
            guard app.window != nil,app.settingsVisible,!app.busy,
                  app.status.stringValue.contains("Scegli una cartella") else{return}
            guard !app.prepare.isEnabled,app.tier==nil,app.chosen==nil else{fail("Scelta iniziale implicita");return}
            let v=app.window.contentView!
            if let rep=v.bitmapImageRepForCachingDisplay(in:v.bounds){
                v.cacheDisplay(in:v.bounds,to:rep)
                try? rep.representation(using:.png,properties:[:])?.write(to:out.appendingPathComponent("inizializzazione.png"))
            }
            app.chosen=URL(fileURLWithPath:disk);app.edition(tier=="plus" ? app.plus:app.base);step=1
        case 1:
            guard app.prepare.isEnabled else{return}
            app.prepare.performClick(nil);step=2
        case 2:
            guard app.workspace != nil,!app.settingsVisible else{return}
            // The personal catalog may contain more than the 25 Mondello photos.
            js("document.querySelectorAll('#gallery article').length"){ if ($0 as? Int ?? 0) >= 25 {self.step=3} }
        case 3:
            js("document.querySelector('#query').value='occhi';document.querySelector('#search-form').requestSubmit();true"){_ in self.step=4}
        case 4:
            js("document.querySelector('#results-title')?.textContent.includes('occhi') && document.querySelectorAll('#gallery article').length>=2 && document.querySelector('#gallery img')?.naturalWidth>0"){if $0 as? Bool == true {self.step=5}}
        case 5:
            js("document.querySelector('.card-image').click(); document.querySelector('#photo-dialog').open"){result in
                guard result as? Bool == true else{self.fail("Anteprima");return}
                self.step=self.tier=="plus" ? 6:8
            }
        case 6:
            js("document.querySelector('#photo-dialog details').open=true;document.querySelector('#photo-dialog details input').value='Quanti occhi sono visibili?'; document.querySelector('#photo-dialog details form').requestSubmit();true"){_ in self.step=7}
        case 7:
            js("document.querySelector('#photo-dialog details p')?.textContent || ''"){result in
                let s=result as? String ?? ""
                if !s.isEmpty && !s.contains("osservando"){
                    guard s.lowercased().contains("occh") || s.lowercased().contains("due") else{self.fail(s);return}
                    print("Risposta in finestra:",s);self.step=8
                }
            }
        case 8:
            polling=true
            app.workspace!.web.takeSnapshot(with:nil){img,err in
                self.polling=false
                if let img=img {self.save(img,"fotografia-"+self.tier)}
                self.app.workspace!.page("/studio");self.step=9
            }
        case 9:
            js("document.getElementById('status')?.textContent || ''"){result in
                if (result as? String ?? "").contains("fotografie disponibili"){self.step=10}
            }
        case 10:
            js("document.querySelector('[data-tab=colori]').click();document.querySelector('[data-color=\"colori freddi\"]').click();true"){_ in self.step=11}
        case 11:
            js("document.querySelectorAll('#color-hits .card').length"){n in
                if (n as? Int ?? 0)>0 {
                    self.finished=true;print("Wizard, galleria, foto e Studio verificati:",self.tier)
                    self.app.engine?.stop();NSApp.terminate(nil)
                }
            }
        default:break
        }
    }
}
