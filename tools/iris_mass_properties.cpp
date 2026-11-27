// Parse a Stonefish scenario headless (no ROS, no GPU) and print the mass properties of every
// robot link: CG and CB in the link origin frame, principal inertia, and each compound part.
// Scenario includes must be plain paths: $(find ...) is resolved by stonefish_ros2, not here.
//
// Written for the Stonefish 1.6 API (the refactored one: Get* methods, unique_ptr ownership).
#include <Stonefish/core/ConsoleSimulationApp.h>
#include <Stonefish/core/SimulationManager.h>
#include <Stonefish/core/ScenarioParser.h>
#include <Stonefish/core/Robot.h>
#include <Stonefish/entities/SolidEntity.h>
#include <Stonefish/entities/solids/Compound.h>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <memory>
#include <string>
#include <utility>

namespace
{

// Owns the scenario file path and builds the scenario when the app asks for it.
class Mgr final : public sf::SimulationManager
{
public:
    explicit Mgr(std::string f) : sf::SimulationManager(100.0), file_(std::move(f)) {}

    void BuildScenario() override
    {
        sf::ScenarioParser parser(this);
        const bool ok = parser.Parse(file_);
        // The parser's own log holds the reason a scenario was rejected; without it a failure is
        // just a message on stderr.
        parser.SaveLog(logPath_);
        if (!ok)
        {
            std::fprintf(stderr, "PARSE FAILED: %s (log: %s)\n", file_.c_str(), logPath_.c_str());
            std::exit(2);
        }
    }

private:
    std::string file_;
    std::string logPath_ = "iris_mass_properties_parser.log";
};

// ConsoleSimulationApp keeps Init() protected; expose it so main() can drive the parse.
class App final : public sf::ConsoleSimulationApp
{
public:
    using sf::ConsoleSimulationApp::ConsoleSimulationApp;

    void InitForTool() { Init(); }
};

void printTransform(const char* label, const sf::Transform& T)
{
    sf::Scalar y, p, r;
    T.getBasis().getEulerYPR(y, p, r);
    const sf::Vector3 o = T.getOrigin();
    std::printf("  %-28s xyz=(%+.4f, %+.4f, %+.4f) rpy=(%+.3f, %+.3f, %+.3f)\n", label, o.x(), o.y(), o.z(), r,
                p, y);
}

} // namespace

int main(int argc, char** argv)
{
    if (argc < 3)
    {
        std::fprintf(stderr, "usage: iris_mass_properties <data dir> <scenario.scn> [nparts]\n");
        return 1;
    }
    const int nparts = argc > 3 ? std::atoi(argv[3]) : 0;
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    auto mgr = std::make_unique<Mgr>(std::string(argv[2]));
    Mgr* mgrRaw = mgr.get();
    App app("iris_mass_properties", std::string(argv[1]), std::move(mgr));
    app.InitForTool();

    for (unsigned int ri = 0;; ++ri)
    {
        sf::Robot* robot = nullptr;
        try
        {
            robot = mgrRaw->GetRobot(ri);
        }
        catch (...)
        {
            break;
        }
        if (robot == nullptr)
            break;

        for (size_t li = 0;; ++li)
        {
            sf::SolidEntity* link = nullptr;
            try
            {
                link = robot->GetLink(li);
            }
            catch (...)
            {
                break;
            }
            if (link == nullptr)
                break;

            std::printf("\n== robot '%s' link '%s': mass %.3f kg, volume %.1f cm3\n", robot->GetName().c_str(),
                        link->GetName().c_str(), link->GetMass(), link->GetVolume() * 1e6);

            const sf::Transform cg2o = link->GetCG2OTransform();
            printTransform("T_CG2O", cg2o);
            printTransform("T_CG2O^-1 (CG pose in O)", cg2o.inverse());

            const sf::Vector3 cbCg = link->GetCb();
            const sf::Vector3 cbO = cg2o.inverse() * cbCg;
            std::printf("  %-28s (%+.4f, %+.4f, %+.4f)\n", "CB in CG frame", cbCg.x(), cbCg.y(), cbCg.z());
            std::printf("  %-28s (%+.4f, %+.4f, %+.4f)\n", "CB in O frame", cbO.x(), cbO.y(), cbO.z());

            const sf::Vector3 inertia = link->GetInertia();
            std::printf("  %-28s (%.3f, %.3f, %.3f)\n", "principal inertia", inertia.x(), inertia.y(), inertia.z());

            auto* compound = dynamic_cast<sf::Compound*>(link);
            if (compound != nullptr && nparts > 0)
            {
                // GetPart() treats an out-of-range id as fatal, so the count is what bounds the loop;
                // nparts only caps the output for a very large body.
                const size_t partCount = compound->GetPartsCount();
                const size_t limit = nparts > 0 ? std::min(partCount, static_cast<size_t>(nparts)) : partCount;
                std::printf("  parts (%zu of %zu, CG of each part in link O frame):\n", limit, partCount);
                for (size_t i = 0; i < limit; ++i)
                {
                    const sf::CompoundPart& part = compound->GetPart(i);
                    if (part.solid == nullptr)
                        break;

                    const sf::Vector3 partCg = (part.origin * part.solid->GetCG2OTransform().inverse()).getOrigin();
                    sf::Scalar y, p, r;
                    part.origin.getBasis().getEulerYPR(y, p, r);
                    std::printf("   %-20s %s m=%6.3f V=%8.1f cm3 buoyant=%d  cg=(%+.4f,%+.4f,%+.4f) origin_yaw=%+.3f\n",
                                part.solid->GetName().c_str(), part.isExternal ? "ext" : "int", part.solid->GetMass(),
                                part.solid->GetVolume() * 1e6, static_cast<int>(part.solid->IsBuoyant()), partCg.x(),
                                partCg.y(), partCg.z(), y);
                }
            }
        }
    }
    return 0;
}
