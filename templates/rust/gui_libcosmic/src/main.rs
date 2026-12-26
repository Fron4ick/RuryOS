//! Минимальный каркас приложения на libcosmic (COSMIC SDK).
//! Сверяйте точный API с версией libcosmic из репозиториев CachyOS.

fn main() -> cosmic::iced::Result {
    cosmic::app::run::<App>(cosmic::app::Settings::default(), ())
}

struct App {
    core: cosmic::app::Core,
}

impl cosmic::Application for App {
    type Executor = cosmic::SingleThreadExecutor;
    type Flags = ();
    type Message = cosmic::app::Message<App>;

    const APP_ID: &'static str = "io.ruryos.Gui";

    fn core(&self) -> &cosmic::app::Core {
        &self.core
    }

    fn core_mut(&mut self) -> &mut cosmic::app::Core {
        &mut self.core
    }

    fn init(
        core: cosmic::app::Core,
        _flags: Self::Flags,
    ) -> (Self, cosmic::app::Task<Self::Message>) {
        (Self { core }, cosmic::app::Task::none())
    }

    fn update(&mut self, message: Self::Message) -> cosmic::app::Task<Self::Message> {
        let _ = message;
        cosmic::app::Task::none()
    }

    fn view(&self) -> cosmic::Element<Self::Message> {
        cosmic::widget::text("rury").into()
    }
}
