import Foundation
import Security
import CryptoKit

// This helper handles one AEAD operation. Secrets cross only stdin/stdout;
// neither the encryption key nor the OAuth state appears in arguments.
enum CredentialError: Error {
    case denied
    case invalidInput
}

let base: [String: Any] = [
    kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "com.aigolfer.commentary.chatgpt",
    kSecAttrAccount as String: "credential-encryption-v1"
]

func savedKey() throws -> Data? {
    var query = base
    query[kSecReturnData as String] = true
    query[kSecMatchLimit as String] = kSecMatchLimitOne
    if CommandLine.arguments.contains("--no-ui") {
        query[kSecUseAuthenticationUI as String] = kSecUseAuthenticationUIFail
    }
    var result: CFTypeRef?
    let status = SecItemCopyMatching(query as CFDictionary, &result)
    if status == errSecItemNotFound { return nil }
    guard status == errSecSuccess, let key = result as? Data, key.count == 32 else {
        throw CredentialError.denied
    }
    return key
}

func key(allowCreate: Bool) throws -> SymmetricKey {
    if let keyData = try savedKey() { return SymmetricKey(data: keyData) }
    guard allowCreate && !CommandLine.arguments.contains("--no-ui") else { throw CredentialError.denied }
    let fresh = SymmetricKey(size: .bits256)
    var item = base
    item[kSecValueData as String] = fresh.withUnsafeBytes { Data($0) }
    let status = SecItemAdd(item as CFDictionary, nil)
    if status == errSecDuplicateItem, let keyData = try savedKey() { return SymmetricKey(data: keyData) }
    guard status == errSecSuccess else { throw CredentialError.denied }
    return fresh
}

do {
    let mode = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : ""
    guard mode == "seal" || mode == "open" else { throw CredentialError.invalidInput }
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard !data.isEmpty && data.count <= 524_288 else { throw CredentialError.invalidInput }
    let secret = try key(allowCreate: mode == "seal")
    let context = Data("com.aigolfer.commentary.chatgpt-state-v1".utf8)
    let output: Data
    if mode == "seal" {
        guard let sealed = try AES.GCM.seal(data, using: secret, authenticating: context).combined else {
            throw CredentialError.invalidInput
        }
        output = sealed
    } else {
        output = try AES.GCM.open(AES.GCM.SealedBox(combined: data), using: secret, authenticating: context)
    }
    FileHandle.standardOutput.write(output)
} catch {
    FileHandle.standardError.write(Data("AI Golfer Keychain unavailable or credential data invalid.\n".utf8))
    exit(1)
}
