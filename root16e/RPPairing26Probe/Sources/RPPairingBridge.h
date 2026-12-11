/**
 * [INPUT]: receives a target host or IPv4 address, TCP port, host label, and private output path.
 * [OUTPUT]: exports fail-closed RPPairing functions to Swift.
 * [POS]: owns the narrow C ABI boundary around the pinned idevice FFI library.
 */
#import <stdint.h>
#import <stddef.h>

/// Returns 1 only after the iOS tunnel exchange and a complete pairing file are written.
int32_t pp26_pair_network(const char *ipv4,
                          uint16_t port,
                          const char *hostname,
                          const char *output_path,
                          char *error_buffer,
                          size_t error_capacity);

/// Resolves a host name or numeric address, then exports a file only after RPPairing succeeds.
int32_t pp26_pair_network_host(const char *host,
                               uint16_t port,
                               const char *hostname,
                               const char *output_path,
                               char *error_buffer,
                               size_t error_capacity);

/// Resolves a host name or numeric address and uses an optional pre-entered trust PIN.
int32_t pp26_pair_network_host_with_pin(const char *host,
                                        uint16_t port,
                                        const char *hostname,
                                        const char *pin,
                                        const char *output_path,
                                        char *error_buffer,
                                        size_t error_capacity);
