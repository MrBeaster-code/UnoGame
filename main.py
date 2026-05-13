import os
import random
import sys
import pygame

WIDTH, HEIGHT = 1280, 720
FPS = 60
CARD_W, CARD_H = 110, 165
SMALL_W, SMALL_H = 70, 105
ROOT = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT, "assets")
CARDS_DIR = os.path.join(ASSETS_DIR, "cards")

COLORS = {
    "red": (211, 47, 47),
    "yellow": (249, 168, 37),
    "green": (46, 125, 50),
    "blue": (21, 101, 192),
    "black": (30, 30, 30),
}


class Card:
    # Одна карта колоды: цвет + значение
    def __init__(self, color, value):
        self.color = color
        self.value = value

    # Возвращает имя файла картинки для карты
    def filename(self):
        if self.color == "black":
            return "wild.png" if self.value == "wild" else "wild_draw_four.png"
        return f"{self.color}_{self.value}.png"

    # Проверяет, является ли карта Wild или +4
    def is_wild(self):
        return self.value in ("wild", "wild_draw_four")

    # Проверяет, можно ли сыграть карту поверх текущей верхней
    def can_play(self, top, active_color):
        if self.is_wild():
            return True
        if self.color == active_color:
            return True
        if top.value == self.value and not top.is_wild():
            return True
        return False


class Deck:
    # Колода карт: создаёт и перемешивает при инициализации
    def __init__(self):
        self.cards = []
        self.build()
        random.shuffle(self.cards)

    # Наполняет колоду стандартным набором карт UNO
    def build(self):
        for color in ("red", "yellow", "green", "blue"):
            self.cards.append(Card(color, "0"))
            for n in range(1, 10):
                self.cards.append(Card(color, str(n)))
                self.cards.append(Card(color, str(n)))
            for action in ("skip", "reverse", "draw_two"):
                self.cards.append(Card(color, action))
                self.cards.append(Card(color, action))
        for _ in range(4):
            self.cards.append(Card("black", "wild"))
            self.cards.append(Card("black", "wild_draw_four"))

    # Берёт верхнюю карту из колоды
    def draw(self):
        if not self.cards:
            return None
        return self.cards.pop()

    # Перетасовывает сброс обратно в колоду
    def refill(self, cards):
        self.cards = list(cards)
        random.shuffle(self.cards)


class Player:
    # Игрок: человек или бот, хранит карты на руке
    def __init__(self, name, is_bot=False):
        self.name = name
        self.hand = []
        self.is_bot = is_bot

    # Возвращает список карт, которые можно сыграть прямо сейчас
    def playable(self, top, active_color):
        return [c for c in self.hand if c.can_play(top, active_color)]


class Game:
    # Состояние партии: колода, игроки, ход, направление
    def __init__(self, vs_bot):
        self.vs_bot = vs_bot
        self.deck = Deck()
        if vs_bot:
            self.players = [Player("Вы"), Player("Бот", is_bot=True)]
        else:
            self.players = [Player("Игрок 1"), Player("Игрок 2")]
        for p in self.players:
            for _ in range(7):
                p.hand.append(self.deck.draw())
        first = self.deck.draw()
        while first.is_wild() or first.value in ("skip", "reverse", "draw_two"):
            self.deck.cards.insert(0, first)
            random.shuffle(self.deck.cards)
            first = self.deck.draw()
        self.discard = [first]
        self.active_color = first.color
        self.current = 0
        self.direction = 1
        self.skip_next = False
        self.pending_draw = 0
        self.winner = None
        self.has_drawn = False

    # Верхняя карта в сбросе
    def top(self):
        return self.discard[-1]

    # Текущий игрок, чей ход
    def cur(self):
        return self.players[self.current]

    # Индекс следующего игрока с учётом направления
    def next_idx(self):
        return (self.current + self.direction) % len(self.players)

    # Берёт карту из колоды, при необходимости перетасовывает сброс
    def draw_card(self):
        if not self.deck.cards:
            top = self.discard[-1]
            rest = self.discard[:-1]
            self.discard = [top]
            self.deck.refill(rest)
        return self.deck.draw()

    # Выдаёт игроку n карт из колоды
    def player_draws(self, player, n):
        for _ in range(n):
            c = self.draw_card()
            if c is None:
                return
            player.hand.append(c)

    # Разыгрывает карту: кладёт в сброс и применяет эффект
    def play(self, card, chosen_color=None):
        self.cur().hand.remove(card)
        self.discard.append(card)
        if card.is_wild():
            self.active_color = chosen_color
        else:
            self.active_color = card.color
        if card.value == "skip":
            self.skip_next = True
        elif card.value == "reverse":
            if len(self.players) == 2:
                self.skip_next = True
            else:
                self.direction *= -1
        elif card.value == "draw_two":
            self.pending_draw = 2
        elif card.value == "wild_draw_four":
            self.pending_draw = 4
        if not self.cur().hand:
            self.winner = self.cur()

    # Завершает ход: применяет штрафы и передаёт очередь
    def end_turn(self):
        if self.winner is not None:
            return
        if self.pending_draw > 0:
            target = self.players[self.next_idx()]
            self.player_draws(target, self.pending_draw)
            self.pending_draw = 0
            self.skip_next = True
        if self.skip_next:
            self.current = (self.current + self.direction * 2) % len(self.players)
            self.skip_next = False
        else:
            self.current = self.next_idx()
        self.has_drawn = False


class Button:
    # Кнопка с текстом: подсвечивается при наведении мыши
    def __init__(self, rect, text, fill=(245, 200, 70), text_color=(25, 25, 25)):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.fill = fill
        self.text_color = text_color

    # Рисует кнопку на экране
    def draw(self, surf, font):
        c = self.fill
        if self.rect.collidepoint(pygame.mouse.get_pos()):
            c = tuple(min(255, x + 25) for x in c)
        pygame.draw.rect(surf, (0, 0, 0), self.rect.inflate(8, 8), border_radius=16)
        pygame.draw.rect(surf, c, self.rect, border_radius=14)
        txt = font.render(self.text, True, self.text_color)
        surf.blit(txt, txt.get_rect(center=self.rect.center))

    # Проверяет, попало ли нажатие в кнопку
    def hit(self, pos):
        return self.rect.collidepoint(pos)


class Assets:
    # Загружает и масштабирует все картинки при старте
    def __init__(self):
        self.bg = pygame.image.load(os.path.join(ASSETS_DIR, "background.png")).convert()
        self.bg = pygame.transform.smoothscale(self.bg, (WIDTH, HEIGHT))
        self.cards = {}
        self.cards_small = {}
        for fn in os.listdir(CARDS_DIR):
            if not fn.endswith(".png"):
                continue
            img = pygame.image.load(os.path.join(CARDS_DIR, fn)).convert_alpha()
            self.cards[fn] = pygame.transform.smoothscale(img, (CARD_W, CARD_H))
            self.cards_small[fn] = pygame.transform.smoothscale(img, (SMALL_W, SMALL_H))
        self.back = self.cards["card_back.png"]
        self.back_small = self.cards_small["card_back.png"]

    # Возвращает картинку карты нужного размера
    def card_image(self, card, small=False):
        return (self.cards_small if small else self.cards)[card.filename()]


class App:
    # Главный класс: инициализирует pygame, шрифты и все экраны
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("UNO")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.assets = Assets()
        self.font_big = pygame.font.SysFont("arialblack", 64)
        self.font_med = pygame.font.SysFont("arial", 28, bold=True)
        self.font_small = pygame.font.SysFont("arial", 20)
        self.state = "menu"
        self.game = None
        self.message = ""
        self.message_timer = 0
        self.bot_delay = 0
        self.color_pick_card = None
        self.pass_screen = False
        self.delayed_fn = None
        self.delayed_frames = 0
        self.menu_buttons = [
            Button((WIDTH // 2 - 200, 290, 400, 70), "Играть с ботом"),
            Button((WIDTH // 2 - 200, 380, 400, 70), "Играть с другом"),
            Button((WIDTH // 2 - 200, 470, 400, 70), "Правила"),
        ]
        self.back_btn = Button((30, 30, 130, 46), "← Назад", fill=(220, 220, 220))
        self.menu_btn = Button((WIDTH - 170, 25, 140, 50), "В меню", fill=(220, 220, 220))
        self.draw_btn_rect = pygame.Rect(WIDTH // 2 - 200, HEIGHT // 2 - CARD_H // 2, CARD_W, CARD_H)
        self.color_btns = [
            Button((WIDTH // 2 - 230, HEIGHT // 2 - 60, 100, 100), "", fill=COLORS["red"]),
            Button((WIDTH // 2 - 110, HEIGHT // 2 - 60, 100, 100), "", fill=COLORS["yellow"]),
            Button((WIDTH // 2 + 10, HEIGHT // 2 - 60, 100, 100), "", fill=COLORS["green"]),
            Button((WIDTH // 2 + 130, HEIGHT // 2 - 60, 100, 100), "", fill=COLORS["blue"]),
        ]
        self.color_names = ["red", "yellow", "green", "blue"]
        self.pass_btn = Button((WIDTH // 2 - 150, HEIGHT // 2 + 40, 300, 70), "Готов")

    # Основной игровой цикл: обработка событий и рендер
    def run(self):
        while True:
            events = pygame.event.get()
            for e in events:
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
            if self.state == "menu":
                self.handle_menu(events)
                self.draw_menu()
            elif self.state == "rules":
                self.handle_rules(events)
                self.draw_rules()
            elif self.state == "game":
                self.handle_game(events)
                self.update_game()
                self.draw_game()
            elif self.state == "gameover":
                self.handle_gameover(events)
                self.draw_game()
                self.draw_gameover()
            pygame.display.flip()
            self.clock.tick(FPS)

    # Показывает сообщение на экране на указанное количество кадров
    def set_message(self, text, frames=120):
        self.message = text
        self.message_timer = frames

    # Обрабатывает нажатия кнопок в главном меню
    def handle_menu(self, events):
        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for i, b in enumerate(self.menu_buttons):
                    if b.hit(e.pos):
                        if i == 0:
                            self.start_game(True)
                        elif i == 1:
                            self.start_game(False)
                        else:
                            self.state = "rules"

    # Рисует главное меню с заголовком и кнопками
    def draw_menu(self):
        self.screen.blit(self.assets.bg, (0, 0))
        shadow = self.font_big.render("UNO", True, (0, 0, 0))
        title = self.font_big.render("UNO", True, (255, 220, 70))
        self.screen.blit(shadow, shadow.get_rect(center=(WIDTH // 2 + 4, 154)))
        self.screen.blit(title, title.get_rect(center=(WIDTH // 2, 150)))
        sub = self.font_med.render("Карточная игра", True, (240, 240, 240))
        self.screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 220)))
        for b in self.menu_buttons:
            b.draw(self.screen, self.font_med)

    # Обрабатывает выход со страницы правил
    def handle_rules(self, events):
        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if self.back_btn.hit(e.pos):
                    self.state = "menu"
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.state = "menu"

    # Рисует страницу с правилами игры
    def draw_rules(self):
        self.screen.blit(self.assets.bg, (0, 0))
        self.back_btn.draw(self.screen, self.font_small)
        title = self.font_big.render("Правила", True, (255, 220, 70))
        self.screen.blit(title, title.get_rect(center=(WIDTH // 2, 80)))
        lines = [
            "Цель: первым избавиться от всех карт.",
            "Каждый получает 7 карт. На стол кладётся первая карта.",
            "В свой ход кладите карту того же цвета или с тем же значением.",
            "Если играть нечем — возьмите карту из колоды.",
            "Если взятую карту можно сыграть — её можно сыграть, иначе ход переходит.",
            "",
            "Особые карты:",
            "  +2  — следующий игрок берёт 2 карты и пропускает ход.",
            "  Skip (Ø) — следующий игрок пропускает ход.",
            "  Reverse (↺) — меняет направление (на двоих работает как Skip).",
            "  Wild — выберите любой цвет.",
            "  +4 — следующий берёт 4 карты, выбираете цвет, ход пропускается.",
            "",
            "Кто первым сбросил все карты — победил!",
        ]
        for i, line in enumerate(lines):
            txt = self.font_small.render(line, True, (255, 255, 255))
            self.screen.blit(txt, (WIDTH // 2 - 420, 170 + i * 32))

    # Создаёт новую партию и переключает экран на игру
    def start_game(self, vs_bot):
        self.game = Game(vs_bot=vs_bot)
        self.state = "game"
        self.color_pick_card = None
        self.bot_delay = 0
        self.message = ""
        self.message_timer = 0
        self.pass_screen = (not vs_bot)

    # Вычисляет координаты карт руки игрока по центру экрана
    def hand_positions(self, count, y):
        if count == 0:
            return []
        if count == 1:
            return [((WIDTH - CARD_W) // 2, y)]
        max_w = WIDTH - 200
        gap = min(CARD_W + 6, (max_w - CARD_W) // (count - 1))
        total = gap * (count - 1) + CARD_W
        start_x = (WIDTH - total) // 2
        return [(start_x + i * gap, y) for i in range(count)]

    # То же, но для маленьких карт противника сверху
    def small_hand_positions(self, count, y):
        if count == 0:
            return []
        if count == 1:
            return [((WIDTH - SMALL_W) // 2, y)]
        max_w = WIDTH - 200
        gap = min(SMALL_W + 4, (max_w - SMALL_W) // (count - 1))
        total = gap * (count - 1) + SMALL_W
        start_x = (WIDTH - total) // 2
        return [(start_x + i * gap, y) for i in range(count)]

    # Возвращает индекс карты под курсором мыши (-1 если нет)
    def hovered_card(self, hand, positions, mouse):
        idx = -1
        for i, (x, y) in enumerate(positions):
            r = pygame.Rect(x, y, CARD_W, CARD_H)
            if r.collidepoint(mouse):
                idx = i
        return idx

    # Обрабатывает ввод игрока во время партии
    def handle_game(self, events):
        g = self.game
        if g is None:
            return
        if self.color_pick_card is not None:
            for e in events:
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    for i, b in enumerate(self.color_btns):
                        if b.hit(e.pos):
                            g.play(self.color_pick_card, self.color_names[i])
                            self.color_pick_card = None
                            self.after_play()
                            return
            return
        if self.pass_screen:
            for e in events:
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    if self.pass_btn.hit(e.pos):
                        self.pass_screen = False
                if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                    self.pass_screen = False
            return
        if g.cur().is_bot:
            return
        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if self.menu_btn.hit(e.pos):
                    self.state = "menu"
                    return
                if self.draw_btn_rect.collidepoint(e.pos):
                    self.player_draws_action()
                    return
                hand = g.cur().hand
                positions = self.hand_positions(len(hand), HEIGHT - CARD_H - 30)
                idx = self.hovered_card(hand, positions, e.pos)
                if idx >= 0:
                    card = hand[idx]
                    if card.can_play(g.top(), g.active_color):
                        if card.is_wild():
                            self.color_pick_card = card
                        else:
                            g.play(card)
                            self.after_play()
                    else:
                        self.set_message("Эту карту нельзя сыграть")

    # Обрабатывает нажатие на колоду: берёт карту и применяет правила
    def player_draws_action(self):
        g = self.game
        if g.has_drawn:
            return
        if g.cur().playable(g.top(), g.active_color):
            self.set_message("У вас есть карты для хода")
            return
        c = g.draw_card()
        if c is None:
            return
        g.cur().hand.append(c)
        g.has_drawn = True
        if c.can_play(g.top(), g.active_color):
            if c.is_wild():
                self.color_pick_card = c
                self.set_message(f"Взяли {self.label(c)} — выберите цвет")
            else:
                g.play(c)
                self.set_message(f"Взяли и сыграли {self.label(c)}")
                self.after_play()
        else:
            self.set_message("Карта не подходит — ход переходит")
            self.schedule(self.after_play, 50)

    # Откладывает вызов функции на заданное число кадров
    def schedule(self, fn, frames):
        self.delayed_fn = fn
        self.delayed_frames = frames

    # Возвращает читаемое название карты для вывода в сообщениях
    def label(self, c):
        m = {"draw_two": "+2", "skip": "Ø", "reverse": "↺",
             "wild": "Wild", "wild_draw_four": "+4"}
        ru = {"red": "красный", "yellow": "жёлтый", "green": "зелёный", "blue": "синий"}
        v = m.get(c.value, c.value)
        if c.color != "black":
            return f"{v} ({ru[c.color]})"
        return v

    # Вызывается после розыгрыша карты: проверяет победу и передаёт ход
    def after_play(self):
        g = self.game
        if g.winner is not None:
            self.state = "gameover"
            return
        g.end_turn()
        if not g.vs_bot and not g.cur().is_bot:
            self.pass_screen = True
        if g.cur().is_bot:
            self.bot_delay = 50

    # Обновляет таймеры и запускает ход бота если его очередь
    def update_game(self):
        if self.message_timer > 0:
            self.message_timer -= 1
            if self.message_timer == 0:
                self.message = ""
        if self.delayed_frames > 0:
            self.delayed_frames -= 1
            if self.delayed_frames == 0 and self.delayed_fn is not None:
                fn = self.delayed_fn
                self.delayed_fn = None
                fn()
                return
        g = self.game
        if g is None or self.color_pick_card is not None or self.pass_screen:
            return
        if g.cur().is_bot:
            if self.bot_delay > 0:
                self.bot_delay -= 1
                return
            self.bot_turn()

    # Логика хода бота: играет карту или берёт из колоды
    def bot_turn(self):
        g = self.game
        bot = g.cur()
        playable = bot.playable(g.top(), g.active_color)
        if playable:
            non_wild = [c for c in playable if not c.is_wild()]
            choice = non_wild[0] if non_wild else playable[0]
            if choice.is_wild():
                color = self.bot_pick_color(bot)
                g.play(choice, color)
            else:
                g.play(choice)
            self.set_message(f"Бот сыграл {self.label(choice)}")
            self.after_play()
            return
        c = g.draw_card()
        if c is None:
            g.end_turn()
            return
        bot.hand.append(c)
        if c.can_play(g.top(), g.active_color):
            if c.is_wild():
                color = self.bot_pick_color(bot)
                g.play(c, color)
            else:
                g.play(c)
            self.set_message(f"Бот взял и сыграл {self.label(c)}")
            self.after_play()
        else:
            self.set_message("Бот взял карту")
            g.end_turn()
            if g.cur().is_bot:
                self.bot_delay = 50

    # Выбирает цвет для Wild: самый частый цвет на руке бота
    def bot_pick_color(self, bot):
        counts = {"red": 0, "yellow": 0, "green": 0, "blue": 0}
        for c in bot.hand:
            if c.color in counts:
                counts[c.color] += 1
        return max(counts, key=counts.get)

    # Рисует весь игровой экран: карты, колода, сброс, интерфейс
    def draw_game(self):
        g = self.game
        self.screen.blit(self.assets.bg, (0, 0))
        opp = g.players[(g.current + 1) % len(g.players)]
        positions = self.small_hand_positions(len(opp.hand), 30)
        for x, y in positions:
            self.screen.blit(self.assets.back_small, (x, y))
        opp_label = self.font_med.render(f"{opp.name}: {len(opp.hand)} карт", True, (255, 255, 255))
        self.screen.blit(opp_label, (40, 50))
        self.screen.blit(self.assets.back, self.draw_btn_rect.topleft)
        deck_label = self.font_small.render(f"Колода: {len(g.deck.cards)}", True, (255, 255, 255))
        self.screen.blit(deck_label, (self.draw_btn_rect.x, self.draw_btn_rect.y + CARD_H + 8))
        top_x = WIDTH // 2 + 60
        top_y = HEIGHT // 2 - CARD_H // 2
        self.screen.blit(self.assets.card_image(g.top()), (top_x, top_y))
        col_rect = pygame.Rect(top_x + CARD_W + 25, top_y + CARD_H // 2 - 30, 60, 60)
        pygame.draw.rect(self.screen, (0, 0, 0), col_rect.inflate(6, 6), border_radius=10)
        pygame.draw.rect(self.screen, COLORS[g.active_color], col_rect, border_radius=8)
        col_label = self.font_small.render("цвет", True, (255, 255, 255))
        self.screen.blit(col_label, col_label.get_rect(center=(col_rect.centerx, col_rect.bottom + 14)))
        cur = g.cur()
        cur_label = self.font_med.render(f"Ход: {cur.name}", True, (255, 240, 120))
        self.screen.blit(cur_label, (40, HEIGHT // 2 - 16))
        if not self.pass_screen and not cur.is_bot:
            hand = cur.hand
            positions = self.hand_positions(len(hand), HEIGHT - CARD_H - 30)
            mouse = pygame.mouse.get_pos()
            hover = self.hovered_card(hand, positions, mouse)
            for i, ((x, y), card) in enumerate(zip(positions, hand)):
                img = self.assets.card_image(card)
                playable = card.can_play(g.top(), g.active_color)
                offset = -14 if i == hover and playable else 0
                if not playable:
                    dim = img.copy()
                    dim.fill((80, 80, 80, 0), special_flags=pygame.BLEND_RGBA_SUB)
                    img = dim
                self.screen.blit(img, (x, y + offset))
        elif cur.is_bot:
            hand = cur.hand
            positions = self.hand_positions(len(hand), HEIGHT - CARD_H - 30)
            for x, y in positions:
                self.screen.blit(self.assets.back, (x, y))
        self.menu_btn.draw(self.screen, self.font_small)
        if self.message:
            box = pygame.Surface((WIDTH, 44), pygame.SRCALPHA)
            box.fill((0, 0, 0, 160))
            self.screen.blit(box, (0, HEIGHT // 2 - 110))
            txt = self.font_med.render(self.message, True, (255, 255, 255))
            self.screen.blit(txt, txt.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 88)))
        if self.color_pick_card is not None:
            self.draw_color_picker()
        if self.pass_screen:
            self.draw_pass_screen()

    # Рисует оверлей выбора цвета для Wild карты
    def draw_color_picker(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))
        title = self.font_med.render("Выберите цвет", True, (255, 255, 255))
        self.screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 110)))
        for b in self.color_btns:
            b.draw(self.screen, self.font_small)

    # Рисует экран передачи хода при игре вдвоём на одном ПК
    def draw_pass_screen(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        self.screen.blit(overlay, (0, 0))
        cur = self.game.cur()
        title = self.font_big.render("Передайте ход", True, (255, 220, 70))
        self.screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 140)))
        sub = self.font_med.render(f"Ходит: {cur.name}", True, (255, 255, 255))
        self.screen.blit(sub, sub.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 60)))
        hint = self.font_small.render("Нажмите «Готов» или пробел, когда сядет нужный игрок", True, (220, 220, 220))
        self.screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20)))
        self.pass_btn.draw(self.screen, self.font_med)

    # Обрабатывает ввод на экране окончания игры
    def handle_gameover(self, events):
        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if self.menu_btn.hit(e.pos):
                    self.state = "menu"
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.state = "menu"

    # Рисует экран победы поверх игрового поля
    def draw_gameover(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))
        title = self.font_big.render("Победа!", True, (255, 220, 70))
        self.screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 80)))
        sub = self.font_med.render(f"{self.game.winner.name} победил", True, (255, 255, 255))
        self.screen.blit(sub, sub.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        self.menu_btn.draw(self.screen, self.font_small)


if __name__ == "__main__":
    App().run()
