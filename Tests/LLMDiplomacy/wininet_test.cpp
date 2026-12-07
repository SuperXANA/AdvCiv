#include "CvLlmDiploTransport.h"

#include <cstdlib>
#include <cstring>
#include <iostream>

int main(int argc, char** argv)
{
    if (argc != 3)
        return 2;

    // The fixture passes only a loopback literal or a checked local alias.
    if (std::strcmp(argv[1], "127.0.0.1") != 0 && std::strcmp(argv[1], "localhost") != 0
            && std::strcmp(argv[1], "advc-llm-loopback.test") != 0)
        return 2;
    LlmDiploTransport::Endpoint endpoint;
    std::memset(&endpoint, 0, sizeof(endpoint));
    std::strcpy(endpoint.host, argv[1]);
    std::strcpy(endpoint.model, "test-model");
    endpoint.port = std::atoi(argv[2]);

    char text[LlmDiploTransport::MAX_TEXT_BYTES + 1];
    int const length = LlmDiploTransport::request(endpoint, "Say \"hello\".\nCaf\303\251", text);
    if (length < 0 || length > LlmDiploTransport::MAX_TEXT_BYTES)
        return 3;
    std::cout.write(text, length);
    return std::cout ? 0 : 4;
}
