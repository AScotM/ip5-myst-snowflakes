#!/usr/bin/env python3

import os
import sys
import time
import signal
import subprocess
import random
import json
import math
import threading
import queue
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque, defaultdict
import curses
import curses.textpad
import atexit
import psutil

try:
    import pyperclip
    HAS_CLIPBOARD = True
except ImportError:
    HAS_CLIPBOARD = False

@dataclass
class MysticConfig:
    update_interval: float = 1.0
    ritual_timeout: float = 30.0
    max_spirits: int = 20
    color_output: bool = True
    show_loopback: bool = False
    ancient_script: bool = False
    log_file: Optional[str] = None
    snow_intensity: float = 1.0
    show_snow: bool = True
    
    def load_from_file(self, filepath: str):
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
                for key, value in data.items():
                    if hasattr(self, key):
                        setattr(self, key, value)
        except (FileNotFoundError, json.JSONDecodeError):
            pass
    
    def save_to_file(self, filepath: str):
        try:
            with open(filepath, 'w') as f:
                json.dump(asdict(self), f, indent=2)
        except Exception:
            pass

class Snowflake:
    def __init__(self, max_width: int, max_height: int):
        self.x = random.randint(0, max_width - 1)
        self.y = random.randint(-10, -1)
        self.speed = random.uniform(0.3, 1.0)
        self.wind = random.uniform(-0.2, 0.2)
        self.char = random.choice(['❄', '✦', '✧', '✩', '❅', '❆', '•', '.'])
        self.brightness = random.uniform(0.5, 1.0)
        self.size = random.randint(0, 2)
        self.max_width = max_width
        self.max_height = max_height
        self.lifetime = random.randint(100, 300)
        self.age = 0
        
    def update(self, wind_strength: float = 0.0):
        self.age += 1
        self.y += self.speed
        self.x += self.wind + wind_strength * 0.3
        
        if self.x < 0:
            self.x = self.max_width - 1
        elif self.x >= self.max_width:
            self.x = 0
            
        if self.y >= self.max_height:
            self.y = 0
            self.x = random.randint(0, self.max_width - 1)
            self.speed = random.uniform(0.3, 1.0)
            
        return self.age < self.lifetime

class WhisperHandler:
    
    def __init__(self, max_messages: int = 100):
        self.whispers = deque(maxlen=max_messages)
        self.colors = {
            "INFO": 1,
            "WARNING": 2,
            "ERROR": 3,
            "SPIRIT": 4,
            "RITUAL": 5,
            "SNOW": 6
        }
    
    def add_whisper(self, source: str, message: str, level: str = "INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        whisper = {
            'time': timestamp,
            'source': source,
            'message': message,
            'level': level
        }
        self.whispers.append(whisper)
        return whisper

class NetworkEntity:
    def __init__(self, name: str, interface: str):
        self.name = name
        self.interface = interface
        self.rx_bytes = 0
        self.tx_bytes = 0
        self.rx_rate = 0.0
        self.tx_rate = 0.0
        self.rx_history = deque(maxlen=60)
        self.tx_history = deque(maxlen=60)
        self.essence = random.uniform(0.1, 1.0)
        self.last_seen = time.time()
        self.whispers: deque = deque(maxlen=5)
        self.addresses: List[str] = []
        self.is_up: bool = True
        self.snow_zone: bool = False
        
        self.connection_type = self._detect_connection_type()
        self.display_name = self._generate_spirit_name()
        self.snow_color = self._generate_snow_color()
        
    def _generate_spirit_name(self) -> str:
        themes = {
            'eth': ['North', 'South', 'East', 'West', 'Arctic', 'Alpine'],
            'wla': ['Sky', 'Cloud', 'Storm', 'Wind', 'Breeze', 'Gale'],
            'enp': ['Frost', 'Ice', 'Glacier', 'Crystal', 'Frozen'],
            'wlp': ['Drift', 'Flurry', 'Blizzard', 'Snow', 'White'],
            'tun': ['Cave', 'Ice Cave', 'Tunnel', 'Frostbite', 'Chill'],
            'tap': ['Lake', 'Frozen Lake', 'Ice Sheet', 'Glacier'],
            'vpn': ['Icewall', 'Frostwall', 'Coldwall', 'Snowwall'],
            'br-': ['Bridge', 'Ice Bridge', 'Frozen Path', 'Trail'],
            'vir': ['Ghost', 'Specter', 'Phantom', 'Shadow', 'Echo'],
        }
        
        interface_type = self.interface[:3].lower()
        
        if interface_type in themes:
            return random.choice(themes[interface_type])
        
        return self.interface[:8]
    
    def _detect_connection_type(self) -> str:
        iface_lower = self.interface.lower()
        if iface_lower.startswith(('eth', 'en', 'em')):
            return 'GROUND'
        elif iface_lower.startswith(('wlan', 'wlp', 'wlo', 'wi-')):
            return 'SKY'
        elif iface_lower.startswith(('tun', 'tap', 'vpn')):
            return 'ICE CAVE'
        elif iface_lower.startswith(('vir', 'veth', 'docker', 'br-', 'bond')):
            return 'FROST SPIRIT'
        elif iface_lower == 'lo':
            return 'SELF'
        else:
            return 'UNKNOWN'
    
    def _generate_snow_color(self) -> int:
        colors = {
            'GROUND': 1,      # Blue
            'SKY': 2,         # Cyan
            'ICE CAVE': 3,    # White
            'FROST SPIRIT': 4,# Magenta
            'SELF': 5,        # Green
            'UNKNOWN': 6      # Yellow
        }
        return colors.get(self.connection_type, 1)
    
    def add_whisper(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.whispers.append(f"[{timestamp}] {message}")
    
    def update_statistics(self, rx_bytes: int, tx_bytes: int, time_diff: float):
        if time_diff > 0:
            self.rx_rate = (rx_bytes - self.rx_bytes) / time_diff
            self.tx_rate = (tx_bytes - self.tx_bytes) / time_diff
            
            self.rx_history.append(self.rx_rate)
            self.tx_history.append(self.tx_rate)
        
        self.rx_bytes = rx_bytes
        self.tx_bytes = tx_bytes
        self.last_seen = time.time()
        
        self.snow_zone = (self.rx_rate + self.tx_rate) > 100_000

class CrossPlatformNetworkScanner:
    
    @staticmethod
    def get_network_stats() -> Dict[str, Dict[str, Any]]:
        stats = {}
        
        try:
            net_io = psutil.net_io_counters(pernic=True)
            net_addrs = psutil.net_if_addrs()
            net_status = psutil.net_if_stats()
            
            for iface, io in net_io.items():
                stats[iface] = {
                    'rx_bytes': io.bytes_recv,
                    'tx_bytes': io.bytes_sent,
                    'rx_packets': io.packets_recv,
                    'tx_packets': io.packets_sent,
                    'rx_errors': io.errin,
                    'tx_errors': io.errout,
                    'rx_dropped': io.dropin,
                    'tx_dropped': io.dropout,
                    'addresses': [
                        addr.address for addr in net_addrs.get(iface, [])
                        if hasattr(addr, 'family') and getattr(addr.family, 'value', -1) == 2
                    ],
                    'is_up': net_status.get(iface, type('obj', (), {'isup': False})).isup
                }
                
        except (AttributeError, NotImplementedError):
            try:
                with open('/proc/net/dev', 'r') as f:
                    lines = f.readlines()[2:]
                
                for line in lines:
                    if ':' not in line:
                        continue
                    
                    iface, data = line.split(':', 1)
                    iface = iface.strip()
                    values = data.split()
                    
                    if len(values) >= 16:
                        stats[iface] = {
                            'rx_bytes': int(values[0]),
                            'tx_bytes': int(values[8]),
                            'rx_packets': int(values[1]),
                            'tx_packets': int(values[9]),
                            'rx_errors': int(values[2]),
                            'tx_errors': int(values[10]),
                            'rx_dropped': int(values[3]),
                            'tx_dropped': int(values[11]),
                            'addresses': CrossPlatformNetworkScanner.get_interface_addresses(iface),
                            'is_up': True
                        }
                        
            except (FileNotFoundError, PermissionError):
                pass
        
        return stats
    
    @staticmethod
    def get_interface_addresses(interface: str) -> List[str]:
        addresses = []
        
        try:
            methods = [
                CrossPlatformNetworkScanner._get_addresses_psutil,
                CrossPlatformNetworkScanner._get_addresses_ip_command,
                CrossPlatformNetworkScanner._get_addresses_ifconfig,
            ]
            
            for method in methods:
                addresses = method(interface)
                if addresses:
                    break
                    
        except Exception:
            pass
            
        return addresses
    
    @staticmethod
    def _get_addresses_psutil(interface: str) -> List[str]:
        addrs = psutil.net_if_addrs().get(interface, [])
        return [
            addr.address for addr in addrs
            if hasattr(addr, 'family') and getattr(addr.family, 'value', -1) == 2
        ]
    
    @staticmethod
    def _get_addresses_ip_command(interface: str) -> List[str]:
        try:
            result = subprocess.run(
                ['ip', '-o', '-4', 'addr', 'show', interface],
                capture_output=True, text=True, timeout=1
            )
            addresses = []
            for line in result.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 4:
                    ip = parts[3].split('/')[0]
                    if ip and ip != '127.0.0.1':
                        addresses.append(ip)
            return addresses
        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
            return []
    
    @staticmethod
    def _get_addresses_ifconfig(interface: str) -> List[str]:
        try:
            result = subprocess.run(
                ['ifconfig', interface],
                capture_output=True, text=True, timeout=1
            )
            addresses = []
            for line in result.stdout.splitlines():
                if 'inet ' in line:
                    parts = line.split()
                    ip_idx = parts.index('inet') + 1
                    if ip_idx < len(parts):
                        ip = parts[ip_idx]
                        if ip and ip != '127.0.0.1':
                            addresses.append(ip)
            return addresses
        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
            return []

class NetworkMystic:
    
    def __init__(self, config: MysticConfig):
        self.config = config
        self.entities: Dict[str, NetworkEntity] = {}
        self.whispers = WhisperHandler()
        self.last_update = time.time()
        self.running = False
        self.colors_initialized = False
        self.sorted_entities = []
        self.snowflakes: List[Snowflake] = []
        self.last_snow_update = time.time()
        self.wind_strength = 0.0
        self.snow_intensity = config.snow_intensity
        self.screen_height = 0
        self.screen_width = 0
        
    def init_colors(self):
        if not self.config.color_output:
            return
            
        try:
            curses.start_color()
            curses.use_default_colors()
            
            color_pairs = [
                (1, curses.COLOR_BLUE, -1),      # Ground interfaces
                (2, curses.COLOR_CYAN, -1),      # Sky interfaces
                (3, curses.COLOR_WHITE, -1),     # Ice cave
                (4, curses.COLOR_MAGENTA, -1),   # Frost spirit
                (5, curses.COLOR_GREEN, -1),     # Self
                (6, curses.COLOR_YELLOW, -1),    # Unknown
                (7, curses.COLOR_WHITE, -1),     # Snow
                (8, curses.COLOR_CYAN, -1),      # Highlight
            ]
            
            for pair, fg, bg in color_pairs:
                curses.init_pair(pair, fg, bg)
                
            self.colors_initialized = True
        except:
            self.colors_initialized = False
    
    def format_rate(self, rate: float) -> str:
        if rate >= 1_000_000_000:
            return f"{rate / 1_000_000_000:.1f}G"
        elif rate >= 1_000_000:
            return f"{rate / 1_000_000:.1f}M"
        elif rate >= 1_000:
            return f"{rate / 1_000:.1f}K"
        else:
            return f"{rate:.0f}B"
    
    def format_rate_bar(self, rate: float, max_rate: float = 100_000_000) -> str:
        if max_rate <= 0:
            return "[----------]"
        
        ratio = min(rate / max_rate, 1.0)
        filled = int(ratio * 10)
        return "[" + "■" * filled + "□" * (10 - filled) + "]"
    
    def init_snow(self, width: int, height: int):
        self.screen_width = width
        self.screen_height = height
        self.snowflakes = []
        
        num_flakes = int(width * height * 0.01 * self.snow_intensity)
        
        for _ in range(num_flakes):
            self.snowflakes.append(Snowflake(width, height))
    
    def update_snow(self):
        if not self.config.show_snow:
            return
            
        current_time = time.time()
        
        total_traffic = sum(entity.rx_rate + entity.tx_rate for entity in self.entities.values())
        
        self.wind_strength = math.sin(current_time * 0.5) * 0.5
        
        active_snow_zones = sum(1 for entity in self.entities.values() if entity.snow_zone)
        
        self.snow_intensity = self.config.snow_intensity * (1 + active_snow_zones * 0.2)
        
        self.snowflakes = [flake for flake in self.snowflakes 
                          if flake.update(self.wind_strength)]
        
        target_flakes = int(self.screen_width * self.screen_height * 0.01 * self.snow_intensity)
        
        while len(self.snowflakes) < target_flakes:
            self.snowflakes.append(Snowflake(self.screen_width, self.screen_height))
        
        if len(self.snowflakes) > target_flakes * 1.2:
            self.snowflakes = self.snowflakes[:target_flakes]
    
    def draw_snow(self, screen):
        if not self.config.show_snow:
            return
            
        for flake in self.snowflakes:
            if 0 <= flake.y < self.screen_height and 0 <= flake.x < self.screen_width:
                try:
                    if self.colors_initialized:
                        screen.attron(curses.color_pair(7))
                    screen.addch(int(flake.y), int(flake.x), flake.char)
                    if self.colors_initialized:
                        screen.attroff(curses.color_pair(7))
                except curses.error:
                    pass
    
    def perform_rituals(self):
        self.whispers.add_whisper("Mystic", "Summoning blizzard...", "RITUAL")
        self.snow_intensity = min(self.snow_intensity * 1.5, 3.0)
        
        for entity in self.entities.values():
            entity.essence = min(entity.essence * 1.1, 1.0)
            entity.add_whisper("Cold essence flows")
    
    def draw_veil(self, screen):
        self.screen_height, self.screen_width = screen.getmaxyx()
        
        if not self.snowflakes:
            self.init_snow(self.screen_width, self.screen_height)
        
        self.update_snow()
        
        screen.clear()
        
        self.draw_snow(screen)
        
        overlay_height = min(25, self.screen_height - 5)
        overlay_width = min(80, self.screen_width - 4)
        
        start_x = (self.screen_width - overlay_width) // 2
        start_y = (self.screen_height - overlay_height) // 2
        
        header = f"❄ NETWORK BLIZZARD ❄ {datetime.now().strftime('%H:%M:%S')}"
        header_x = start_x + (overlay_width - len(header)) // 2
        
        try:
            if self.colors_initialized:
                screen.attron(curses.color_pair(8))
            screen.addstr(start_y, header_x, header)
            if self.colors_initialized:
                screen.attroff(curses.color_pair(8))
        except curses.error:
            pass
        
        table_start_y = start_y + 2
        
        try:
            screen.addstr(table_start_y, start_x + 2, "-" * (overlay_width - 4))
        except curses.error:
            pass
        
        column_width = overlay_width // 6 - 1
        
        headers = ["IFACE", "TYPE", "STATUS", "RX", "TX", "TOTAL"]
        col_positions = [start_x + 2]
        current_pos = start_x + 2
        
        for header in headers:
            if header == "IFACE":
                col_width = column_width
            elif header in ["RX", "TX", "TOTAL"]:
                col_width = 10
            else:
                col_width = 12
            
            try:
                if self.colors_initialized:
                    screen.attron(curses.A_BOLD)
                screen.addstr(table_start_y + 1, current_pos, header[:col_width])
                if self.colors_initialized:
                    screen.attroff(curses.A_BOLD)
            except curses.error:
                pass
            
            current_pos += col_width + 1
            col_positions.append(current_pos)
        
        try:
            screen.addstr(table_start_y + 2, start_x + 2, "-" * (overlay_width - 4))
        except curses.error:
            pass
        
        row = table_start_y + 3
        max_rate = 0
        
        for entity in self.sorted_entities:
            if entity.rx_rate + entity.tx_rate > max_rate:
                max_rate = entity.rx_rate + entity.tx_rate
        
        if max_rate == 0:
            max_rate = 100_000_000
        
        for entity in self.sorted_entities[:self.config.max_spirits]:
            if row >= table_start_y + overlay_height - 5:
                break
            
            col = start_x + 2
            
            interface_name = entity.display_name
            if len(interface_name) > column_width:
                interface_name = interface_name[:column_width-2] + ".."
            
            try:
                if self.colors_initialized:
                    screen.attron(curses.color_pair(entity.snow_color))
                screen.addstr(row, col, interface_name.ljust(column_width))
                if self.colors_initialized:
                    screen.attroff(curses.color_pair(entity.snow_color))
            except curses.error:
                pass
            
            col += column_width + 1
            
            conn_type = entity.connection_type[:11]
            try:
                screen.addstr(row, col, conn_type.ljust(12))
            except curses.error:
                pass
            col += 12 + 1
            
            status = "☀" if entity.is_up else "☁"
            try:
                screen.addstr(row, col, status.ljust(6))
            except curses.error:
                pass
            col += 6 + 1
            
            rx_rate = self.format_rate(entity.rx_rate)
            try:
                screen.addstr(row, col, f"{rx_rate}/s".ljust(10))
            except curses.error:
                pass
            col += 10 + 1
            
            tx_rate = self.format_rate(entity.tx_rate)
            try:
                screen.addstr(row, col, f"{tx_rate}/s".ljust(10))
            except curses.error:
                pass
            col += 10 + 1
            
            total_rate = self.format_rate(entity.rx_rate + entity.tx_rate)
            try:
                screen.addstr(row, col, f"{total_rate}/s")
            except curses.error:
                pass
            
            if entity.snow_zone:
                try:
                    screen.addch(row, col - 1, '❄')
                except curses.error:
                    pass
            
            row += 1
            
            if entity.addresses and row < table_start_y + overlay_height - 2:
                addr_str = ""
                for addr in entity.addresses[:1]:
                    if len(addr_str) + len(addr) + 2 < overlay_width - (col - start_x):
                        if addr_str:
                            addr_str += ", "
                        addr_str += addr
                
                if addr_str:
                    try:
                        if self.colors_initialized:
                            screen.attron(curses.color_pair(8))
                        screen.addstr(row, start_x + column_width + 4, f"📍 {addr_str}")
                        if self.colors_initialized:
                            screen.attroff(curses.color_pair(8))
                    except curses.error:
                        pass
                row += 1
            
            row += 1
        
        try:
            screen.addstr(table_start_y + overlay_height - 3, start_x + 2, "-" * (overlay_width - 4))
        except curses.error:
            pass
        
        help_y = table_start_y + overlay_height - 1
        
        help_text = "q:Quit  Space:Blizzard  r:Refresh  l:Loopback  s:Snow  +/-:Intensity"
        help_x = start_x + (overlay_width - len(help_text)) // 2
        
        try:
            if self.colors_initialized:
                screen.attron(curses.A_BOLD)
            screen.addstr(help_y, help_x, help_text)
            if self.colors_initialized:
                screen.attroff(curses.A_BOLD)
        except curses.error:
            pass
        
        stats_y = start_y + overlay_height + 1
        
        total_rx = sum(e.rx_rate for e in self.entities.values())
        total_tx = sum(e.tx_rate for e in self.entities.values())
        
        stats_text = f"Total: {self.format_rate(total_rx)}/s ↓ {self.format_rate(total_tx)}/s ↑ | "
        stats_text += f"Snow: {self.snow_intensity:.1f}x | Wind: {self.wind_strength:+.1f}"
        
        stats_x = start_x + (overlay_width - len(stats_text)) // 2
        
        try:
            screen.addstr(stats_y, stats_x, stats_text)
        except curses.error:
            pass
        
        screen.refresh()
    
    def cleanup(self):
        self.running = False
    
    def start(self):
        curses.wrapper(self.run_ritual)
    
    def run_ritual(self, screen):
        self.init_colors()
        
        curses.curs_set(0)
        curses.noecho()
        curses.cbreak()
        screen.nodelay(1)
        
        self.running = True
        self.whispers.add_whisper("Mystic", "Winter begins...", "SNOW")
        
        last_render = time.time()
        render_interval = 1.0 / 30.0
        
        try:
            while self.running:
                current_time = time.time()
                
                key = screen.getch()
                
                if key == ord('q'):
                    self.running = False
                elif key == ord(' '):
                    self.perform_rituals()
                elif key == ord('r'):
                    self.whispers.add_whisper("Mystic", "Winter refreshed", "INFO")
                elif key == ord('l'):
                    self.config.show_loopback = not self.config.show_loopback
                    status = "shown" if self.config.show_loopback else "hidden"
                    self.whispers.add_whisper("Mystic", f"Self spirits {status}", "INFO")
                elif key == ord('s'):
                    self.config.show_snow = not self.config.show_snow
                    status = "ON" if self.config.show_snow else "OFF"
                    self.whispers.add_whisper("Mystic", f"Snow {status}", "SNOW")
                elif key == ord('+'):
                    self.snow_intensity = min(self.snow_intensity + 0.2, 3.0)
                    self.config.snow_intensity = self.snow_intensity
                    self.whispers.add_whisper("Mystic", f"Snow intensity: {self.snow_intensity:.1f}", "SNOW")
                elif key == ord('-'):
                    self.snow_intensity = max(self.snow_intensity - 0.2, 0.2)
                    self.config.snow_intensity = self.snow_intensity
                    self.whispers.add_whisper("Mystic", f"Snow intensity: {self.snow_intensity:.1f}", "SNOW")
                elif key == curses.KEY_RESIZE:
                    try:
                        curses.update_lines_cols()
                        screen.clear()
                        screen.refresh()
                    except:
                        pass
                
                if current_time - self.last_update >= self.config.update_interval:
                    stats = CrossPlatformNetworkScanner.get_network_stats()
                    self._update_from_stats(stats, current_time)
                    
                    self.sorted_entities = sorted(
                        self.entities.values(),
                        key=lambda x: x.rx_rate + x.tx_rate,
                        reverse=True
                    )
                
                if current_time - last_render >= render_interval:
                    self.draw_veil(screen)
                    last_render = current_time
                
                time.sleep(0.001)
                
        except KeyboardInterrupt:
            self.running = False
        finally:
            self.cleanup()
    
    def _update_from_stats(self, stats: Dict[str, Dict[str, Any]], current_time: float):
        found_interfaces = set()
        time_diff = current_time - self.last_update
        
        for interface, data in stats.items():
            if interface == 'lo' and not self.config.show_loopback:
                continue
                
            found_interfaces.add(interface)
            
            if interface not in self.entities:
                entity = NetworkEntity(interface, interface)
                self.entities[interface] = entity
                self.whispers.add_whisper("Winter", 
                    f"Frost spirit '{entity.display_name}' appears", "SPIRIT")
            
            entity = self.entities[interface]
            entity.update_statistics(
                data['rx_bytes'],
                data['tx_bytes'],
                time_diff if time_diff > 0 else 1.0
            )
            
            entity.addresses = data.get('addresses', [])
            entity.is_up = data.get('is_up', True)
        
        expired = []
        current_time = time.time()
        for iface, entity in self.entities.items():
            if iface not in found_interfaces:
                if current_time - entity.last_seen > self.config.ritual_timeout:
                    expired.append(iface)
        
        for iface in expired:
            spirit = self.entities.pop(iface)
            self.whispers.add_whisper("Winter",
                f"Frost spirit '{spirit.display_name}' melts away", "SPIRIT")
        
        self.last_update = current_time

def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Network Blizzard - A snowy network monitoring tool',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('--config', '-c', help='Configuration file')
    parser.add_argument('--interval', '-i', type=float, default=1.0,
                       help='Update interval in seconds')
    parser.add_argument('--log', '-l', help='Log file path')
    parser.add_argument('--no-color', action='store_true',
                       help='Disable color output')
    parser.add_argument('--max-spirits', '-m', type=int, default=20,
                       help='Maximum number of interfaces to display')
    parser.add_argument('--show-loopback', action='store_true',
                       help='Show loopback interface')
    parser.add_argument('--no-snow', action='store_true',
                       help='Disable snow effect')
    parser.add_argument('--snow-intensity', type=float, default=1.0,
                       help='Snow intensity (0.1 to 3.0)')
    parser.add_argument('--version', '-v', action='version',
                       version='Network Blizzard 1.0.0')
    
    args = parser.parse_args()
    
    config = MysticConfig()
    
    if args.config:
        config.load_from_file(args.config)
    
    if args.interval:
        config.update_interval = args.interval
    if args.log:
        config.log_file = args.log
    if args.no_color:
        config.color_output = False
    if args.max_spirits:
        config.max_spirits = args.max_spirits
    if args.show_loopback:
        config.show_loopback = True
    if args.no_snow:
        config.show_snow = False
    if args.snow_intensity:
        config.snow_intensity = max(0.1, min(args.snow_intensity, 3.0))
    
    print("Starting Network Blizzard...")
    print("Controls: q=Quit Space=Blizzard r=Refresh l=Loopback s=Snow +/-=Intensity")
    
    mystic = NetworkMystic(config)
    
    atexit.register(mystic.cleanup)
    signal.signal(signal.SIGINT, lambda s, f: setattr(mystic, 'running', False))
    signal.signal(signal.SIGTERM, lambda s, f: setattr(mystic, 'running', False))
    
    try:
        mystic.start()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
