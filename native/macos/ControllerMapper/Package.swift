// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "ControllerMapper",
    platforms: [
        .macOS(.v13),
    ],
    products: [
        .executable(name: "controller-mapper", targets: ["ControllerMapper"]),
    ],
    targets: [
        .executableTarget(
            name: "ControllerMapper",
            path: "Sources"
        ),
    ]
)
