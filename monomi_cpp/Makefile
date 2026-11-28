CC = g++
CFLAGS = -O3 -std=c++17 -Wall -pthread -Iinclude
TARGET = monomi_engine_linux

SRCS = src/main.cpp
OBJS = $(SRCS:.cpp=.o)

all: $(TARGET)

$(TARGET): $(SRCS)
	$(CC) $(CFLAGS) $(SRCS) -o $(TARGET)

clean:
	rm -f $(TARGET) *.bin

