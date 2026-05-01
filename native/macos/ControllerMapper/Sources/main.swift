import Foundation
import GameController
import CoreGraphics
import ApplicationServices

struct ActionBinding: Decodable {
    let type: String
    let label: String
    let key: String?
    let keys: [String]?
    let mouseButton: String?
    let deltaY: Int32?
    let threshold: Float?
    let special: String?

    enum CodingKeys: String, CodingKey {
        case type
        case label
        case key
        case keys
        case mouseButton = "mouse_button"
        case deltaY = "delta_y"
        case threshold
        case special
    }

    var resolvedKeys: [String] {
        if let keys, !keys.isEmpty {
            return keys
        }
        if let key {
            return [key]
        }
        return []
    }
}

struct StickMoveBinding: Decodable {
    let mode: String
    let deadzone: Float
    let multiplier: Float
    let sensitivity: Int
}

struct RightStickBinding: Decodable {
    let deadzone: Float
    let up: ActionBinding
    let down: ActionBinding
    let left: ActionBinding
    let right: ActionBinding
}

struct TriggerBindings: Decodable {
    let left: ActionBinding
    let right: ActionBinding
}

struct AppBindings: Decodable {
    let schemaVersion: Int
    let appName: String
    let displayName: String
    let notes: String
    let leftStick: StickMoveBinding
    let rightStick: RightStickBinding
    let triggers: TriggerBindings
    let buttons: [String: ActionBinding]
    let dpad: [String: ActionBinding]

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case appName = "app_name"
        case displayName = "display_name"
        case notes
        case leftStick = "left_stick"
        case rightStick = "right_stick"
        case triggers
        case buttons
        case dpad
    }
}

final class Mapper: @unchecked Sendable {
    private let bindings: AppBindings
    private var lastButtons: [String: Bool] = [:]
    private var timer: Timer?

    init(bindings: AppBindings) {
        self.bindings = bindings
    }

    func start() {
        requestAccessibility()

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(controllerConnected),
            name: .GCControllerDidConnect,
            object: nil
        )

        let displayName = bindings.displayName
        GCController.startWirelessControllerDiscovery {
            print("Controller discovery started for \(displayName)")
        }

        for controller in GCController.controllers() {
            configure(controller)
        }

        timer = Timer.scheduledTimer(withTimeInterval: 1.0 / 60.0, repeats: true) { [weak self] _ in
            self?.tick()
        }

        RunLoop.main.run()
    }

    private func requestAccessibility() {
        let options: NSDictionary = ["AXTrustedCheckOptionPrompt": true]
        let trusted = AXIsProcessTrustedWithOptions(options)

        if !trusted {
            print("Accessibility permission required.")
            print("Enable this app in System Settings > Privacy & Security > Accessibility.")
        }
    }

    @objc private func controllerConnected(_ notification: Notification) {
        guard let controller = notification.object as? GCController else { return }
        configure(controller)
    }

    private func configure(_ controller: GCController) {
        guard controller.extendedGamepad != nil else {
            print("Connected controller does not expose extendedGamepad profile")
            return
        }

        print("Controller connected: \(controller.vendorName ?? "Unknown Controller")")
    }

    private func tick() {
        guard let gamepad = GCController.controllers().first?.extendedGamepad else { return }

        moveMouse(
            dx: gamepad.leftThumbstick.xAxis.value,
            dy: -gamepad.leftThumbstick.yAxis.value,
            multiplier: bindings.leftStick.multiplier,
            deadzone: bindings.leftStick.deadzone
        )

        holdAction("right_pan", active: gamepad.rightThumbstick.xAxis.value > bindings.rightStick.deadzone, action: bindings.rightStick.right)
        holdAction("left_pan", active: gamepad.rightThumbstick.xAxis.value < -bindings.rightStick.deadzone, action: bindings.rightStick.left)
        holdAction("up_pan", active: gamepad.rightThumbstick.yAxis.value > bindings.rightStick.deadzone, action: bindings.rightStick.up)
        holdAction("down_pan", active: gamepad.rightThumbstick.yAxis.value < -bindings.rightStick.deadzone, action: bindings.rightStick.down)

        holdAction("right_trigger", active: gamepad.rightTrigger.value > (bindings.triggers.right.threshold ?? 0.45), action: bindings.triggers.right)
        holdAction("left_trigger", active: gamepad.leftTrigger.value > (bindings.triggers.left.threshold ?? 0.45), action: bindings.triggers.left)

        fireButton("a", pressed: gamepad.buttonA.isPressed)
        fireButton("b", pressed: gamepad.buttonB.isPressed)
        fireButton("x", pressed: gamepad.buttonX.isPressed)
        fireButton("y", pressed: gamepad.buttonY.isPressed)
        fireButton("lb", pressed: gamepad.leftShoulder.isPressed)
        fireButton("rb", pressed: gamepad.rightShoulder.isPressed)
        fireButton("back", pressed: gamepad.buttonOptions?.isPressed ?? false)
        fireButton("start", pressed: gamepad.buttonMenu.isPressed)
        fireButton("guide", pressed: gamepad.buttonHome?.isPressed ?? false)
        fireButton("left_stick_press", pressed: gamepad.leftThumbstickButton?.isPressed ?? false)
        fireButton("right_stick_press", pressed: gamepad.rightThumbstickButton?.isPressed ?? false)

        fireDpad("up", pressed: gamepad.dpad.up.isPressed)
        fireDpad("down", pressed: gamepad.dpad.down.isPressed)
        fireDpad("left", pressed: gamepad.dpad.left.isPressed)
        fireDpad("right", pressed: gamepad.dpad.right.isPressed)
    }

    private func fireButton(_ name: String, pressed: Bool) {
        guard let action = bindings.buttons[name] else { return }
        applyButtonAction(name, pressed: pressed, action: action)
    }

    private func fireDpad(_ direction: String, pressed: Bool) {
        guard let action = bindings.dpad[direction] else { return }
        applyButtonAction("dpad_\(direction)", pressed: pressed, action: action)
    }

    private func applyButtonAction(_ name: String, pressed: Bool, action: ActionBinding) {
        let wasPressed = lastButtons[name] ?? false

        switch action.type {
        case "key_tap", "key_combo_tap", "mouse_button_tap", "special_tap":
            if pressed && !wasPressed {
                fireTap(action)
            }
        case "key_hold", "key_combo_hold", "mouse_button_hold":
            if pressed && !wasPressed {
                pressDown(action)
            } else if !pressed && wasPressed {
                pressUp(action)
            }
        default:
            break
        }

        lastButtons[name] = pressed
    }

    private func holdAction(_ name: String, active: Bool, action: ActionBinding) {
        let wasActive = lastButtons[name] ?? false

        if active && !wasActive {
            if action.type == "scroll" {
                scroll(deltaY: action.deltaY ?? 0)
            } else {
                pressDown(action)
            }
        } else if !active && wasActive {
            if action.type != "scroll" {
                pressUp(action)
            }
        } else if active && wasActive && action.type == "scroll" {
            scroll(deltaY: action.deltaY ?? 0)
        }

        lastButtons[name] = active
    }

    private func fireTap(_ action: ActionBinding) {
        let resolved = resolve(action)
        switch resolved.type {
        case "key_tap", "key_combo_tap":
            keyTap(resolvedKeyCodes(for: resolved))
        case "mouse_button_tap":
            if let button = mouseButton(for: resolved) {
                mouseClick(button)
            }
        default:
            break
        }
    }

    private func pressDown(_ action: ActionBinding) {
        let resolved = resolve(action)
        switch resolved.type {
        case "key_hold", "key_combo_hold":
            keyDown(resolvedKeyCodes(for: resolved))
        case "mouse_button_hold":
            if let button = mouseButton(for: resolved) {
                mouseButtonDown(button)
            }
        default:
            break
        }
    }

    private func pressUp(_ action: ActionBinding) {
        let resolved = resolve(action)
        switch resolved.type {
        case "key_hold", "key_combo_hold":
            keyUp(resolvedKeyCodes(for: resolved))
        case "mouse_button_hold":
            if let button = mouseButton(for: resolved) {
                mouseButtonUp(button)
            }
        default:
            break
        }
    }

    private func keyTap(_ keyCodes: [CGKeyCode]) {
        keyDown(keyCodes)
        keyUp(keyCodes)
    }

    private func keyDown(_ keyCodes: [CGKeyCode]) {
        for keyCode in keyCodes {
            CGEvent(keyboardEventSource: nil, virtualKey: keyCode, keyDown: true)?
                .post(tap: .cghidEventTap)
        }
    }

    private func keyUp(_ keyCodes: [CGKeyCode]) {
        for keyCode in keyCodes.reversed() {
            CGEvent(keyboardEventSource: nil, virtualKey: keyCode, keyDown: false)?
                .post(tap: .cghidEventTap)
        }
    }

    private func moveMouse(dx: Float, dy: Float, multiplier: Float, deadzone: Float) {
        guard abs(dx) > deadzone || abs(dy) > deadzone else { return }
        guard let locEvent = CGEvent(source: nil) else { return }

        let current = locEvent.location
        let next = CGPoint(
            x: current.x + CGFloat(dx * multiplier),
            y: current.y + CGFloat(dy * multiplier)
        )

        CGEvent(
            mouseEventSource: nil,
            mouseType: .mouseMoved,
            mouseCursorPosition: next,
            mouseButton: .left
        )?.post(tap: .cghidEventTap)
    }

    private func mouseClick(_ button: CGMouseButton) {
        mouseButtonDown(button)
        mouseButtonUp(button)
    }

    private func mouseButtonDown(_ button: CGMouseButton) {
        postMouseButtonEvent(button: button, isDown: true)
    }

    private func mouseButtonUp(_ button: CGMouseButton) {
        postMouseButtonEvent(button: button, isDown: false)
    }

    private func postMouseButtonEvent(button: CGMouseButton, isDown: Bool) {
        guard let source = CGEvent(source: nil) else { return }
        let location = source.location
        let type: CGEventType
        switch (button, isDown) {
        case (.left, true):
            type = .leftMouseDown
        case (.left, false):
            type = .leftMouseUp
        case (.right, true):
            type = .rightMouseDown
        case (.right, false):
            type = .rightMouseUp
        default:
            type = isDown ? .otherMouseDown : .otherMouseUp
        }

        CGEvent(
            mouseEventSource: nil,
            mouseType: type,
            mouseCursorPosition: location,
            mouseButton: button
        )?.post(tap: .cghidEventTap)
    }

    private func scroll(deltaY: Int32) {
        CGEvent(
            scrollWheelEvent2Source: nil,
            units: .pixel,
            wheelCount: 1,
            wheel1: deltaY,
            wheel2: 0,
            wheel3: 0
        )?.post(tap: .cghidEventTap)
    }

    private func resolvedKeyCodes(for action: ActionBinding) -> [CGKeyCode] {
        let resolved = resolve(action)
        let keys = resolved.resolvedKeys
        return keys.compactMap { keyCode(for: $0) }
    }

    private func resolve(_ action: ActionBinding) -> ActionBinding {
        if action.type == "special_tap", action.special == "system_menu" {
            return ActionBinding(
                type: "key_combo_tap",
                label: action.label,
                key: nil,
                keys: ["command", "space"],
                mouseButton: nil,
                deltaY: nil,
                threshold: nil,
                special: nil
            )
        }
        return action
    }

    private func keyCode(for key: String) -> CGKeyCode? {
        let map: [String: CGKeyCode] = [
            "enter": 36,
            "escape": 53,
            "tab": 48,
            "delete": 51,
            "space": 49,
            "f": 3,
            "g": 5,
            "h": 4,
            "m": 46,
            "p": 35,
            "r": 15,
            "s": 1,
            "v": 9,
            "z": 6,
            "left": 123,
            "right": 124,
            "down": 125,
            "up": 126,
            "shift": 56,
            "control": 59,
            "alt": 58,
            "command": 55,
            "meta": 55
        ]
        return map[key]
    }

    private func mouseButton(for action: ActionBinding) -> CGMouseButton? {
        switch action.mouseButton {
        case "left":
            return .left
        case "middle":
            return .center
        case "right":
            return .right
        default:
            return nil
        }
    }
}

private enum ControllerCommand {
    case validate(URL)
    case run(URL)
}

private func loadBindings(from url: URL) throws -> AppBindings {
    let data = try Data(contentsOf: url)
    return try JSONDecoder().decode(AppBindings.self, from: data)
}

private func parseCommand() -> ControllerCommand {
    let args = Array(CommandLine.arguments.dropFirst())
    guard args.count == 2 else {
        fputs("Usage: controller-mapper validate <config.json> | controller-mapper run <config.json>\n", stderr)
        Foundation.exit(2)
    }

    let url = URL(fileURLWithPath: args[1])
    switch args[0] {
    case "validate":
        return .validate(url)
    case "run":
        return .run(url)
    default:
        fputs("Unknown command: \(args[0])\n", stderr)
        Foundation.exit(2)
    }
}

do {
    switch parseCommand() {
    case .validate(let url):
        let bindings = try loadBindings(from: url)
        print("Validated bindings for \(bindings.displayName)")
    case .run(let url):
        let bindings = try loadBindings(from: url)
        Mapper(bindings: bindings).start()
    }
} catch {
    fputs("Failed: \(error)\n", stderr)
    Foundation.exit(1)
}
