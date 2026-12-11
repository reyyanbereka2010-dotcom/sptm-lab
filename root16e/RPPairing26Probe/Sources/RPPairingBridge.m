/**
 * [INPUT]: accepts a target host or address and the idevice RPPairing FFI library.
 * [OUTPUT]: performs the iOS Remote Pairing tunnel exchange and writes a valid file only on success.
 * [POS]: is the sole C adapter between the Swift UI and the external idevice ABI. It uses
 *        the iOS tunnel entry point because the pairing-only entry point is for tvOS.
 */
#import "RPPairingBridge.h"

#include "idevice.h"
#include <arpa/inet.h>
#include <netdb.h>
#include <netinet/in.h>
#include <stdio.h>
#include <string.h>

static void pp26_clear_error(char *buffer, size_t capacity) {
    if (buffer != NULL && capacity != 0) {
        buffer[0] = '\0';
    }
}

static void pp26_set_error(char *buffer, size_t capacity, const char *message) {
    if (buffer == NULL || capacity == 0) {
        return;
    }
    if (message == NULL || message[0] == '\0') {
        message = "The pairing library returned an unspecified error.";
    }
    snprintf(buffer, capacity, "%s", message);
}

static int32_t pp26_fail_ffi(struct IdeviceFfiError *error,
                             char *error_buffer,
                             size_t error_capacity) {
    pp26_set_error(error_buffer, error_capacity, error == NULL ? NULL : error->message);
    if (error != NULL) {
        idevice_error_free(error);
    }
    return 0;
}

static const char *pp26_pin_callback(void *context) {
    const char *pin = (const char *)context;
    return pin == NULL || pin[0] == '\0' ? "000000" : pin;
}

static void pp26_free_tunnel_handles(struct AdapterHandle **adapter,
                                     struct RsdHandshakeHandle **handshake) {
    if (handshake != NULL && *handshake != NULL) {
        rsd_handshake_free(*handshake);
        *handshake = NULL;
    }
    if (adapter != NULL && *adapter != NULL) {
        adapter_free(*adapter);
        *adapter = NULL;
    }
}

static int32_t pp26_pair_address(const idevice_sockaddr *address,
                                 idevice_socklen_t address_length,
                                 const char *hostname,
                                 const char *pin,
                                 const char *output_path,
                                 char *error_buffer,
                                 size_t error_capacity) {
    struct RpPairingFileHandle *pairing_file = NULL;
    struct IdeviceFfiError *error = rp_pairing_file_generate(hostname, &pairing_file);
    if (error != NULL) {
        return pp26_fail_ffi(error, error_buffer, error_capacity);
    }

    struct AdapterHandle *adapter = NULL;
    struct RsdHandshakeHandle *handshake = NULL;
    const char *(*pin_callback)(void *) =
        pin != NULL && pin[0] != '\0' ? pp26_pin_callback : NULL;
    void *pin_context = pin_callback == NULL ? NULL : (void *)pin;
    error = tunnel_create_rppairing(address,
                                    address_length,
                                    hostname,
                                    pairing_file,
                                    pin_callback,
                                    pin_context,
                                    &adapter,
                                    &handshake);
    if (error != NULL) {
        pp26_free_tunnel_handles(&adapter, &handshake);
        rp_pairing_file_free(pairing_file);
        return pp26_fail_ffi(error, error_buffer, error_capacity);
    }

    if (adapter == NULL || handshake == NULL) {
        pp26_free_tunnel_handles(&adapter, &handshake);
        rp_pairing_file_free(pairing_file);
        pp26_set_error(error_buffer, error_capacity,
                       "The iOS Remote Pairing exchange returned no complete tunnel handles; no file was exported.");
        return 0;
    }

    error = rp_pairing_file_write(pairing_file, output_path);
    if (error != NULL) {
        pp26_free_tunnel_handles(&adapter, &handshake);
        rp_pairing_file_free(pairing_file);
        return pp26_fail_ffi(error, error_buffer, error_capacity);
    }

    struct RpPairingFileHandle *round_trip = NULL;
    error = rp_pairing_file_read(output_path, &round_trip);
    if (error != NULL) {
        pp26_free_tunnel_handles(&adapter, &handshake);
        rp_pairing_file_free(pairing_file);
        return pp26_fail_ffi(error, error_buffer, error_capacity);
    }
    rp_pairing_file_free(round_trip);

    pp26_free_tunnel_handles(&adapter, &handshake);
    rp_pairing_file_free(pairing_file);
    return 1;
}

int32_t pp26_pair_network(const char *ipv4,
                          uint16_t port,
                          const char *hostname,
                          const char *output_path,
                          char *error_buffer,
                          size_t error_capacity) {
    pp26_clear_error(error_buffer, error_capacity);
    if (ipv4 == NULL || hostname == NULL || output_path == NULL ||
        ipv4[0] == '\0' || hostname[0] == '\0' || output_path[0] == '\0') {
        pp26_set_error(error_buffer, error_capacity, "Address, host label, and output path are required.");
        return 0;
    }

    struct sockaddr_in address;
    memset(&address, 0, sizeof(address));
    address.sin_len = (uint8_t)sizeof(address);
    address.sin_family = AF_INET;
    address.sin_port = htons(port);
    if (inet_pton(AF_INET, ipv4, &address.sin_addr) != 1) {
        pp26_set_error(error_buffer, error_capacity, "The target must be a numeric IPv4 address.");
        return 0;
    }

    return pp26_pair_address((const idevice_sockaddr *)&address,
                             (idevice_socklen_t)sizeof(address),
                             hostname,
                             NULL,
                             output_path,
                             error_buffer,
                             error_capacity);
}

int32_t pp26_pair_network_host(const char *host,
                               uint16_t port,
                               const char *hostname,
                               const char *output_path,
                               char *error_buffer,
                               size_t error_capacity) {
    return pp26_pair_network_host_with_pin(host,
                                           port,
                                           hostname,
                                           NULL,
                                           output_path,
                                           error_buffer,
                                           error_capacity);
}

int32_t pp26_pair_network_host_with_pin(const char *host,
                                        uint16_t port,
                                        const char *hostname,
                                        const char *pin,
                                        const char *output_path,
                                        char *error_buffer,
                                        size_t error_capacity) {
    pp26_clear_error(error_buffer, error_capacity);
    if (host == NULL || hostname == NULL || output_path == NULL ||
        host[0] == '\0' || hostname[0] == '\0' || output_path[0] == '\0') {
        pp26_set_error(error_buffer, error_capacity, "Target host, host label, and output path are required.");
        return 0;
    }
    if (port == 0) {
        pp26_set_error(error_buffer, error_capacity, "The target TCP port must be non-zero.");
        return 0;
    }

    char service[6];
    snprintf(service, sizeof(service), "%u", (unsigned)port);

    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_protocol = IPPROTO_TCP;

    struct addrinfo *results = NULL;
    const int resolution = getaddrinfo(host, service, &hints, &results);
    if (resolution != 0) {
        pp26_set_error(error_buffer, error_capacity, gai_strerror(resolution));
        return 0;
    }

    char last_error[1024] = {0};
    int32_t success = 0;
    for (const struct addrinfo *candidate = results;
         candidate != NULL;
         candidate = candidate->ai_next) {
        if (candidate->ai_addr == NULL || candidate->ai_addrlen == 0) {
            continue;
        }

        char candidate_error[1024] = {0};
        if (pp26_pair_address((const idevice_sockaddr *)candidate->ai_addr,
                              (idevice_socklen_t)candidate->ai_addrlen,
                              hostname,
                              pin,
                              output_path,
                              candidate_error,
                              sizeof(candidate_error)) == 1) {
            success = 1;
            break;
        }
        if (candidate_error[0] != '\0') {
            snprintf(last_error, sizeof(last_error), "%s", candidate_error);
        }
    }
    freeaddrinfo(results);

    if (success == 1) {
        return 1;
    }
    pp26_set_error(error_buffer,
                   error_capacity,
                   last_error[0] == '\0' ? "No usable address answered the Remote Pairing exchange." : last_error);
    return 0;
}
