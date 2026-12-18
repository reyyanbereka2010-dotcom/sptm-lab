/**
 * [INPUT]: SwiftUI; `UnsealView` from the adjacent `UnsealView.swift`.
 * [OUTPUT]: the `@main` scene entry point that mounts `UnsealView` as the
 *           sole window of the hotd0g proof app.
 * [POS]: app entry of the vendored hotd0g carrier; the original upstream
 *        `ContentView` is kept untouched beside it.
 */
//
//  Hotd0gApp.swift
//  hotd0g
//
//  Created by Simon Münch on 7/24/26.
//

import SwiftUI

@main
struct Hotd0gApp: App {
    var body: some Scene {
        WindowGroup { UnsealView() }
    }
}
