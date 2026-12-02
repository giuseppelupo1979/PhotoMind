import AppKit
import Foundation

final class Application: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let resources = Bundle.main.resourceURL!
    var window: NSWindow!
    var engine: Engine?
    var workspace: Workspace?
    var chosen: URL?
    var tier: String?
    var busy = false
    var revision = 0
    var activeFolder = "", activeTier = ""
    var pathLabel = NSTextField(labelWithString:"")
    var status = NSTextField(wrappingLabelWithString:"")
    var base = NSButton(), plus = NSButton(), prepare = NSButton(), folder = NSButton()
    var engineMenu: NSMenuItem!
    var settingsVisible = false
    var guideWindow: NSWindow?
    var quitting = false
    let spinner = NSProgressIndicator()
    var configURL: URL {
        if let i=CommandLine.arguments.firstIndex(of:"--test-profile"), i+1<CommandLine.arguments.count {
            return URL(fileURLWithPath:CommandLine.arguments[i+1])
        }
        return FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
            .appendingPathComponent("PhotoMind Studio").appendingPathComponent("preferences.json")
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        let menus=NSMenu(), appItem=NSMenuItem(); menus.addItem(appItem)
        let appMenu=NSMenu(); appItem.submenu=appMenu
        engineMenu=appMenu.addItem(withTitle:"Impostazioni AI…",action:#selector(settings),keyEquivalent:",")
        engineMenu.target=self
        appMenu.addItem(.separator());appMenu.addItem(withTitle:"Esci da PhotoMind Studio",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let editItem=NSMenuItem();menus.addItem(editItem);let edit=NSMenu(title:"Modifica");editItem.submenu=edit
        for (name,sel,key) in [("Annulla","undo:","z"),("Taglia","cut:","x"),("Copia","copy:","c"),("Incolla","paste:","v"),("Seleziona tutto","selectAll:","a")] {
            edit.addItem(withTitle:name,action:NSSelectorFromString(sel),keyEquivalent:key)
        }
        let helpRoot=NSMenuItem();menus.addItem(helpRoot);let help=NSMenu(title:"Aiuto");helpRoot.submenu=help
        for (title,name) in [("Primo avvio ed edizioni","DESKTOP"),("Manuale della galleria","MANUALE"),("Manuale dello Studio","STUDIO")] {
            let item=help.addItem(withTitle:title,action:#selector(showGuide(_:)),keyEquivalent:"")
            item.representedObject=name;item.target=self
        }
        NSApp.mainMenu=menus
        window=NSWindow(contentRect:NSRect(x:0,y:0,width:1120,height:770),styleMask:[.titled,.closable,.resizable,.miniaturizable],backing:.buffered,defer:false)
        window.title="PhotoMind Studio";window.minSize=NSSize(width:640,height:540);window.center();window.delegate=self
        window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
        launchEngine()
    }

    func launchEngine() {
        do {
            let fresh=try Engine(resources:resources,profile:configURL)
            fresh.progress={ [weak self] text in self?.status.stringValue=text }
            fresh.disconnected={ [weak self, weak fresh] in
                guard let self=self, let fresh=fresh, self.engine === fresh else {return}
                self.engineStopped()
            }
            engine=fresh
            start()
        } catch { showSetup(error.localizedDescription) }
    }

    /// The Python engine exited on its own: say so and offer a restart instead of leaving a dead window.
    func engineStopped() {
        guard !quitting else {return}
        workspace?.close();workspace=nil;engine=nil
        showSetup("Il motore di PhotoMind si è interrotto. Le modifiche allo Studio non salvate sono andate perse. Premi Riavvia il motore.")
    }

    @objc func restartEngine() {
        guard !busy else {return}
        engine?.stop();launchEngine()
    }

    @objc func showGuide(_ item:NSMenuItem) {
        guard let name=item.representedObject as? String,
              let text=try? String(contentsOf:resources.appendingPathComponent("Guide/"+name+".md"),encoding:.utf8) else {return}
        let guide=guideWindow ?? NSWindow(contentRect:NSRect(x:0,y:0,width:780,height:650),styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
        guideWindow=guide;guide.isReleasedWhenClosed=false;guide.title=item.title
        let scroll=NSScrollView();scroll.hasVerticalScroller=true
        let view=NSTextView();view.isEditable=false;view.font = .systemFont(ofSize:15)
        view.isVerticallyResizable=true;view.autoresizingMask=[.width]
        view.textContainerInset=NSSize(width:18,height:16);view.string=text
        scroll.documentView=view;guide.contentView=scroll;guide.center();guide.makeKeyAndOrderFront(nil)
    }

    func start() {
        showSetup("Controllo della configurazione…")
        setBusy(true)
        guard let engine=engine else {showSetup("Il motore non è in esecuzione.");return}
        engine.call(["op":"state"]) { result in
            self.setBusy(false)
            switch result {
            case .success(let data):
                if data["ready"] as? Bool == true { self.openWorkspace(data) }
                else { self.status.stringValue="Scegli una cartella e un’edizione per continuare." }
            case .failure(let error): self.status.stringValue=error.localizedDescription
            }
        }
    }

    func label(_ text:String, _ size:CGFloat, _ weight:NSFont.Weight = .regular)->NSTextField {
        let view=NSTextField(wrappingLabelWithString:text);view.font = .systemFont(ofSize:size,weight:weight)
        view.setContentCompressionResistancePriority(.required,for:.vertical); return view
    }

    func showSetup(_ text:String) {
        settingsVisible=true
        let outer=NSView(), stack=NSStackView()
        stack.orientation = .vertical;stack.alignment = .leading;stack.spacing=12
        stack.translatesAutoresizingMaskIntoConstraints=false;outer.addSubview(stack)
        NSLayoutConstraint.activate([stack.centerXAnchor.constraint(equalTo:outer.centerXAnchor),stack.centerYAnchor.constraint(equalTo:outer.centerYAnchor),
            stack.widthAnchor.constraint(lessThanOrEqualToConstant:650),stack.leadingAnchor.constraint(greaterThanOrEqualTo:outer.leadingAnchor,constant:24),
            stack.trailingAnchor.constraint(lessThanOrEqualTo:outer.trailingAnchor,constant:-24)])
        window.contentView=outer
        let header=NSStackView(views:[NSImageView(image:NSApp.applicationIconImage),label("Prepara PhotoMind Studio",28,.semibold)])
        header.views.first?.widthAnchor.constraint(equalToConstant:48).isActive=true
        header.views.first?.heightAnchor.constraint(equalToConstant:48).isActive=true
        stack.addArrangedSubview(header)
        stack.addArrangedSubview(label("Dove vuoi conservare modelli, cache e catalogo?",18,.medium))
        stack.addArrangedSubview(label("Scegli una cartella sul Mac o su un disco esterno. Per riusare l’archivio esistente, seleziona la sua cartella PhotoMind o il disco che la contiene.",14))
        folder=NSButton(title:"Scegli cartella…",target:self,action:#selector(pick));stack.addArrangedSubview(folder)
        pathLabel=NSTextField(wrappingLabelWithString:chosen?.path ?? "Nessuna destinazione selezionata");pathLabel.isSelectable=true;stack.addArrangedSubview(pathLabel)
        stack.addArrangedSubview(label("Quali funzioni vuoi usare?",18,.medium))
        base=NSButton(radioButtonWithTitle:"Base · Ricerca fotografica con SigLIP 2",target:self,action:#selector(edition(_:)))
        plus=NSButton(radioButtonWithTitle:"Plus · Base e domande sulle foto con Qwen3-VL 8B",target:self,action:#selector(edition(_:)))
        for b in [base,plus] { stack.addArrangedSubview(b) }
        base.state=tier=="base" ? .on : .off;plus.state=tier=="plus" ? .on : .off
        stack.addArrangedSubview(label("Base richiede circa 1,54 GB di modelli. Plus aggiunge circa 5,78 GB. I file già presenti vengono verificati e riutilizzati.",13))
        status=NSTextField(wrappingLabelWithString:text);status.isSelectable=true;stack.addArrangedSubview(status)
        spinner.style = .spinning;spinner.controlSize = .small;spinner.isDisplayedWhenStopped=false
        prepare=NSButton(title:"Prepara l’app",target:self,action:#selector(installModels))
        let actions=NSStackView(views:[prepare,spinner])
        if engine == nil || engine?.process.isRunning == false {
            actions.addArrangedSubview(NSButton(title:"Riavvia il motore",target:self,action:#selector(restartEngine)))
        } else if workspace != nil {
            actions.addArrangedSubview(NSButton(title:"Torna all’archivio",target:self,action:#selector(cancelSettings)))
        } else if FileManager.default.fileExists(atPath:configURL.path) {
            actions.addArrangedSubview(NSButton(title:"Riapri la configurazione salvata",target:self,action:#selector(retry)))
        }
        stack.addArrangedSubview(actions);setBusy(false)
    }

    func setBusy(_ value:Bool) {
        busy=value;folder.isEnabled = !value;base.isEnabled = !value;plus.isEnabled = !value
        if value { spinner.startAnimation(nil) } else { spinner.stopAnimation(nil) }
        prepare.isEnabled=false;engineMenu.isEnabled = !value
    }
    @objc func cancelSettings() {
        guard !busy,let workspace=workspace else {return}
        revision+=1;settingsVisible=false;window.contentView=workspace.web
    }
    @objc func retry() { if !busy { start() } }
    @objc func settings() {
        guard !busy, !settingsVisible else {return}
        chosen = activeFolder.isEmpty ? nil : URL(fileURLWithPath:activeFolder)
        tier=activeTier
        showSetup("Configurazione attuale. Seleziona un’altra edizione o destinazione per modificarla.");preview()
    }
    @objc func pick() {
        let p=NSOpenPanel();p.canChooseFiles=false;p.canChooseDirectories=true;p.canCreateDirectories=true;p.allowsMultipleSelection=false
        p.prompt="Usa questa cartella"
        p.beginSheetModal(for:window) { answer in if answer == .OK { self.chosen=p.url;self.pathLabel.stringValue=p.url?.path ?? "";self.preview() } }
    }
    @objc func edition(_ b:NSButton) {
        tier = b === plus ? "plus" : "base";base.state = b === base ? .on : .off;plus.state = b === plus ? .on : .off;preview()
    }
    func preview() {
        revision+=1;let current=revision;prepare.isEnabled=false
        guard let chosen=chosen,let tier=tier, engine != nil else {status.stringValue="Scegli sia la cartella sia l’edizione.";return}
        status.stringValue="Verifica del disco…"
        engine!.call(["op":"plan","path":chosen.path,"tier":tier]) { result in
            guard self.revision==current, self.settingsVisible, !self.busy else {return}
            switch result {
            case .failure(let e):self.status.stringValue=e.localizedDescription
            case .success(let d):
                let gb = { (key:String) -> String in String(format:"%.2f",locale:Locale.current,((d[key] as? NSNumber)?.doubleValue ?? 0) / 1e9) }
                self.pathLabel.stringValue=d["folder"] as? String ?? chosen.path
                self.prepare.isEnabled=d["enough"] as? Bool == true
                self.status.stringValue=self.prepare.isEnabled ? "Download stimato: "+gb("download")+" GB. Disponibili: "+gb("free")+" GB." : "Spazio insufficiente per questa edizione."
            }
        }
    }
    @objc func installModels() {
        guard !busy,prepare.isEnabled,let chosen=chosen,let tier=tier else {return}
        if workspace?.dirty == true {
            let alert=NSAlert();alert.messageText="Applicare le impostazioni AI?"
            alert.informativeText="L’archivio verrà riaperto. Se hai modifiche in Studio, torna all’archivio e salvale prima di continuare."
            alert.addButton(withTitle:"Applica");alert.addButton(withTitle:"Torna indietro")
            if alert.runModal() != .alertFirstButtonReturn {return}
        }
        revision+=1;setBusy(true);status.stringValue="Preparazione sul disco scelto…"
        guard let engine=engine else {return}
        engine.call(["op":"install","path":chosen.path,"tier":tier]) { result in
            self.setBusy(false)
            switch result {
            case .success(let data):self.openWorkspace(data)
            case .failure(let e):self.status.stringValue=e.localizedDescription;self.prepare.isEnabled=true
            }
        }
    }

    func openWorkspace(_ data:Payload) {
        do {
            activeFolder=data["folder"] as? String ?? "";activeTier=data["tier"] as? String ?? "base"
            workspace?.close()
            guard let engine=engine else {throw failure("Il motore non è in esecuzione.")}
            let view=try Workspace(resources:resources,engine:engine,plus:activeTier=="plus")
            workspace=view;settingsVisible=false
            view.onQuit={NSApp.terminate(nil)}
            window.contentView=view.web;window.title="PhotoMind Studio · "+activeTier.capitalized
            view.page()
        } catch {showSetup(error.localizedDescription)}
    }
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {
        if workspace?.dirty == true, workspace?.confirm("Uscire senza salvare le modifiche allo Studio?") == false {return .terminateCancel}
        return .terminateNow
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
    func applicationWillTerminate(_ note:Notification) {quitting=true;workspace?.close();engine?.stop()}
}
signal(SIGPIPE,SIG_IGN)
let application=NSApplication.shared
let delegate=Application();application.delegate=delegate;application.run()
